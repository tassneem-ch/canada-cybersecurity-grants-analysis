"""Deduplication of projects and researchers.

Rules (from the specification):

* score >= 95  -> automatic merge
* 80 <= score < 95 -> human review, records are left untouched
* score < 80  -> no merge and no queue entry

Scores combine title similarity, grant identifiers, researcher names, ORCID and
institution overlap. Blocking keeps the candidate set manageable on the full
database (~5k projects, ~5k researchers).
"""
from __future__ import annotations

import logging
import re
from collections import defaultdict
from itertools import combinations

from rapidfuzz import fuzz
from sqlalchemy import select

from core.config import settings
from core.utils import fast_fold, normalize_text, stable_id
from database.models import (
    Award,
    Partnership,
    Project,
    ProjectClassification,
    ProjectInstitution,
    RecordEvidence,
    Researcher,
    ResearcherProject,
)
from database.repository import Repository

log = logging.getLogger("ccrf.dedup")

STOPWORDS = {
    "the", "a", "an", "of", "for", "and", "in", "on", "to", "with", "by", "from",
    "de", "la", "le", "les", "des", "du", "un", "une", "et", "en", "pour", "sur",
    "dans", "avec", "par", "au", "aux", "l", "d",
}


def _tokens(text: str | None) -> list[str]:
    folded = fast_fold(text or "")
    return [t for t in re.split(r"[^a-z0-9]+", folded) if len(t) > 2 and t not in STOPWORDS]


def _title_score(a: Project, b: Project) -> float:
    left = normalize_text(a.title or "")
    right = normalize_text(b.title or "")
    if not left or not right:
        return 0.0
    if left == right:
        return 100.0
    return max(fuzz.token_sort_ratio(left, right), fuzz.partial_ratio(left, right))


class Deduplicator:
    def __init__(self, repo: Repository):
        self.repo = repo
        self.s = repo.s
        cfg = settings()["deduplication"]
        self.auto = float(cfg["auto_merge_threshold"])
        self.review = float(cfg["review_threshold"])
        self.title_weight = float(cfg.get("title_weight", 0.5))
        self.name_weight = float(cfg.get("name_weight", 0.3))
        self.institution_weight = float(cfg.get("institution_weight", 0.2))
        self.stats = {"project_pairs": 0, "project_merged": 0, "project_review": 0,
                      "researcher_pairs": 0, "researcher_merged": 0,
                      "researcher_review": 0}

    # ------------------------------------------------------------------
    def run(self) -> dict:
        self._dedup_projects()
        self._dedup_researchers()
        log.info("dedup complete %s", self.stats)
        return self.stats

    # ------------------------------------------------------------------
    def _project_candidates(self) -> set[tuple[str, str]]:
        projects = list(self.s.execute(select(Project)).scalars())
        by_token: dict[str, list[Project]] = defaultdict(list)
        by_grant: dict[str, list[str]] = defaultdict(list)
        for project in projects:
            tokens = list(dict.fromkeys(_tokens(project.title)))[:8]
            for token in tokens:
                by_token[token].append(project)
        grant_rows = self.s.execute(
            select(Award.grant_identifier, Award.project_id).where(
                Award.grant_identifier.is_not(None), Award.project_id.is_not(None))
        ).all()
        for grant, project_id in grant_rows:
            key = str(grant).strip().lower()
            if key:
                by_grant[key].append(project_id)

        pairs: set[tuple[str, str]] = set()
        for ids in by_grant.values():
            for a, b in combinations(sorted(set(ids)), 2):
                pairs.add((a, b))
        for group in by_token.values():
            if len(group) > 200:  # generic token; rely on other tokens
                continue
            for a, b in combinations(group, 2):
                pairs.add(tuple(sorted((a.project_id, b.project_id))))
            if len(pairs) > 600_000:
                log.warning("project dedup candidate cap reached (%s pairs)", len(pairs))
                break
        return pairs

    def _project_institutions(self, project_ids: set[str]) -> dict[str, set[str]]:
        rows = self.s.execute(
            select(ProjectInstitution.project_id, ProjectInstitution.institution_id)
            .where(ProjectInstitution.project_id.in_(project_ids))
        ).all()
        out: dict[str, set[str]] = defaultdict(set)
        for project_id, institution_id in rows:
            out[project_id].add(institution_id)
        return out

    def _project_year(self, project_id: str) -> int | None:
        years = self.s.execute(
            select(Award.award_year).where(Award.project_id == project_id,
                                           Award.award_year.is_not(None))
        ).scalars().all()
        return min(years) if years else None

    def _dedup_projects(self) -> None:
        projects = {p.project_id: p for p in self.s.execute(select(Project)).scalars()}
        pairs = self._project_candidates()
        involved = {pid for pair in pairs for pid in pair}
        institutions = self._project_institutions(involved)
        years = {pid: self._project_year(pid) for pid in involved}
        self.stats["project_pairs"] = len(pairs)

        seen_auto: set[str] = set()
        for a_id, b_id in sorted(pairs):
            if a_id in seen_auto or b_id in seen_auto:
                continue
            a, b = projects.get(a_id), projects.get(b_id)
            if a is None or b is None:
                continue
            score = self._project_score(a, b, institutions, years)
            if score < self.review:
                continue
            decision = "auto_merge" if score >= self.auto else "review"
            self.repo.add_dedup_match("project", a_id, b_id, score, decision,
                                      evidence=f"title/institution/year similarity {score:.1f}")
            if decision == "auto_merge":
                survivor = self._merge_projects(a, b)
                seen_auto.add(b.project_id if survivor.project_id == a_id else a_id)
                self.stats["project_merged"] += 1
            else:
                self.repo.queue_review("project", b_id,
                                       f"Possible duplicate of {a_id} (score {score:.1f})")
                self.stats["project_review"] += 1

    def _project_score(self, a: Project, b: Project,
                       institutions: dict[str, set[str]],
                       years: dict[str, int | None]) -> float:
        title = _title_score(a, b)
        if title < 60:
            return 0.0
        score = title * self.title_weight
        weight = self.title_weight
        inst_a, inst_b = institutions.get(a.project_id, set()), institutions.get(b.project_id, set())
        if inst_a and inst_b:
            overlap = 1.0 if inst_a & inst_b else 0.0
            score += overlap * self.institution_weight * 100
            weight += self.institution_weight
        year_a, year_b = years.get(a.project_id), years.get(b.project_id)
        if year_a and year_b:
            diff = abs(year_a - year_b)
            year_score = 100.0 if diff == 0 else (60.0 if diff <= 2 else 0.0)
            score += year_score * 0.15
            weight += 0.15
        # same source and exactly the same title is a strong signal
        if a.source_id == b.source_id and normalize_text(a.title) == normalize_text(b.title):
            score = max(score, 97.0 * weight)
        result = round(min(100.0, score / weight), 2)
        # Very short or generic titles ("Cybersecurity", "Network security") are
        # not distinctive enough for an automatic merge even when the institution
        # and year match; send them to human review instead.
        if len(_tokens(a.title)) < 4 and len(_tokens(b.title)) < 4:
            result = min(result, 90.0)
        return result

    def _merge_projects(self, a: Project, b: Project) -> Project:
        survivor, loser = (a, b) if (a.first_seen or a.created_at) <= (b.first_seen or b.created_at) else (b, a)
        group = survivor.dedup_group or stable_id("dedup", "project",
                                                  normalize_text(survivor.title), survivor.source_id)
        survivor.dedup_group = group
        loser.dedup_group = group
        if not survivor.abstract and loser.abstract:
            survivor.abstract = loser.abstract
        if not survivor.description and loser.description:
            survivor.description = loser.description
        if not survivor.title_en and loser.title_en:
            survivor.title_en = loser.title_en
        if not survivor.title_fr and loser.title_fr:
            survivor.title_fr = loser.title_fr

        # awards: move unique components, drop exact natural-key duplicates
        existing_awards = {
            (a.grant_identifier, a.fiscal_year, a.amount_type, a.amount)
            for a in self.s.execute(
                select(Award).where(Award.project_id == survivor.project_id)).scalars()
        }
        for award in self.s.execute(
                select(Award).where(Award.project_id == loser.project_id)).scalars():
            key = (award.grant_identifier, award.fiscal_year, award.amount_type, award.amount)
            if key in existing_awards:
                self.s.delete(award)
            else:
                award.project_id = survivor.project_id
                existing_awards.add(key)
        # partnerships
        self.s.execute(
            Partnership.__table__.update().where(Partnership.project_id == loser.project_id)
            .values(project_id=survivor.project_id)
        )
        # institution links (skip conflicts)
        existing = {row[0] for row in self.s.execute(
            select(ProjectInstitution.institution_id).where(
                ProjectInstitution.project_id == survivor.project_id))}
        for link in self.s.execute(select(ProjectInstitution).where(
                ProjectInstitution.project_id == loser.project_id)).scalars():
            if link.institution_id in existing:
                self.s.delete(link)
            else:
                link.project_id = survivor.project_id
                existing.add(link.institution_id)
        # researcher links
        existing_roles = {(row[0], row[1]) for row in self.s.execute(
            select(ResearcherProject.researcher_id, ResearcherProject.role).where(
                ResearcherProject.project_id == survivor.project_id))}
        for link in self.s.execute(select(ResearcherProject).where(
                ResearcherProject.project_id == loser.project_id)).scalars():
            key = (link.researcher_id, link.role)
            if key in existing_roles or link.researcher_id is None:
                self.s.delete(link)
            else:
                link.project_id = survivor.project_id
                existing_roles.add(key)
        # classification: keep the strongest
        survivor_class = self.s.execute(select(ProjectClassification).where(
            ProjectClassification.project_id == survivor.project_id)).scalars().first()
        for cls in self.s.execute(select(ProjectClassification).where(
                ProjectClassification.project_id == loser.project_id)).scalars():
            if survivor_class is None:
                cls.project_id = survivor.project_id
                survivor_class = cls
            else:
                if (cls.relevance_score or 0) > (survivor_class.relevance_score or 0):
                    survivor_class.main_category = cls.main_category
                    survivor_class.secondary_categories = cls.secondary_categories
                    survivor_class.matched_keywords = cls.matched_keywords
                    survivor_class.relevance_score = cls.relevance_score
                self.s.delete(cls)
        # evidence
        self.s.execute(
            RecordEvidence.__table__.update()
            .where(RecordEvidence.entity_type == "project",
                   RecordEvidence.entity_id == loser.project_id)
            .values(entity_id=survivor.project_id)
        )
        survivor.notes = ((survivor.notes or "") +
                          f" Merged duplicate project {loser.project_id} "
                          f"({loser.title!r}).").strip()
        # Persist moved/removed child rows before deleting the parent project so
        # foreign-key constraints are satisfied regardless of flush ordering.
        self.s.flush()
        self.s.delete(loser)
        self.s.flush()
        return survivor

    # ------------------------------------------------------------------
    def _dedup_researchers(self) -> None:
        researchers = list(self.s.execute(select(Researcher)).scalars())
        by_key: dict[str, list[Researcher]] = defaultdict(list)
        by_orcid: dict[str, list[Researcher]] = defaultdict(list)
        for researcher in researchers:
            name = fast_fold(researcher.full_name)
            by_key[name].append(researcher)
            if researcher.orcid:
                by_orcid[researcher.orcid.strip()].append(researcher)

        pairs: set[tuple[str, str]] = set()
        for group in list(by_key.values()) + list(by_orcid.values()):
            for a, b in combinations(group, 2):
                pairs.add(tuple(sorted((a.researcher_id, b.researcher_id))))
        # fuzzy candidates sharing a surname token
        by_token: dict[str, list[Researcher]] = defaultdict(list)
        for researcher in researchers:
            tokens = [t for t in fast_fold(researcher.full_name).split() if len(t) > 2]
            if tokens:
                by_token[tokens[-1]].append(researcher)
        for group in by_token.values():
            if len(group) <= 200:
                for a, b in combinations(group, 2):
                    pairs.add(tuple(sorted((a.researcher_id, b.researcher_id))))
            if len(pairs) > 300_000:
                log.warning("researcher dedup candidate cap reached (%s pairs)", len(pairs))
                break

        self.stats["researcher_pairs"] = len(pairs)
        lookup = {r.researcher_id: r for r in researchers}
        merged: set[str] = set()
        for a_id, b_id in sorted(pairs):
            if a_id in merged or b_id in merged:
                continue
            a, b = lookup.get(a_id), lookup.get(b_id)
            if a is None or b is None:
                continue
            score = self._researcher_score(a, b)
            if score < self.review:
                continue
            decision = "auto_merge" if score >= self.auto else "review"
            self.repo.add_dedup_match("researcher", a_id, b_id, score, decision,
                                      evidence=f"name/institution/ORCID similarity {score:.1f}")
            if decision == "auto_merge":
                survivor = self._merge_researchers(a, b)
                merged.add(b.researcher_id if survivor.researcher_id == a_id else a_id)
                self.stats["researcher_merged"] += 1
            else:
                self.repo.queue_review("researcher", b_id,
                                       f"Possible duplicate of {a_id} (score {score:.1f})")
                self.stats["researcher_review"] += 1

    def _researcher_score(self, a: Researcher, b: Researcher) -> float:
        if a.orcid and b.orcid:
            if a.orcid.strip().lower() == b.orcid.strip().lower():
                return 100.0
            return 0.0
        name = fuzz.token_sort_ratio(fast_fold(a.full_name), fast_fold(b.full_name))
        if name < 85:
            return 0.0
        if fast_fold(a.full_name) == fast_fold(b.full_name):
            name = 100.0
        score = name * 0.7
        weight = 0.7
        if a.institution_id and b.institution_id:
            same = 100.0 if a.institution_id == b.institution_id else 40.0
            score += same * 0.2
            weight += 0.2
        if a.last_name and b.last_name and fast_fold(a.last_name) == fast_fold(b.last_name):
            score += 80 * 0.1
            weight += 0.1
        return round(min(100.0, score / weight), 2)

    def _merge_researchers(self, a: Researcher, b: Researcher) -> Researcher:
        survivor, loser = (a, b) if a.full_name <= b.full_name else (b, a)
        group = survivor.dedup_group or stable_id("dedup", "researcher",
                                                  fast_fold(survivor.full_name),
                                                  survivor.institution_id or "")
        survivor.dedup_group = group
        loser.dedup_group = group
        for attr in ("orcid", "institution_id", "department", "profile_url",
                     "research_interests", "academic_title", "public_email"):
            if not getattr(survivor, attr) and getattr(loser, attr):
                setattr(survivor, attr, getattr(loser, attr))
        existing = {(row[0], row[1]) for row in self.s.execute(
            select(ResearcherProject.project_id, ResearcherProject.role).where(
                ResearcherProject.researcher_id == survivor.researcher_id))}
        for link in self.s.execute(select(ResearcherProject).where(
                ResearcherProject.researcher_id == loser.researcher_id)).scalars():
            key = (link.project_id, link.role)
            if key in existing:
                self.s.delete(link)
            else:
                link.researcher_id = survivor.researcher_id
                existing.add(key)
        # Persist moved/removed links before deleting the parent researcher;
        # SQLite enforces the foreign key immediately.
        self.s.flush()
        self.s.delete(loser)
        self.s.flush()
        return survivor

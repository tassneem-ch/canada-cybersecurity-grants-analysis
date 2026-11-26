"""Persistence helpers: idempotent upserts with provenance and deduplication."""
from __future__ import annotations

import json
import logging
from datetime import date, datetime
from decimal import Decimal
from typing import Any

from rapidfuzz import fuzz
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session

from core.config import all_sources, institutions as institution_config
from core.utils import (
    clean_text, normalize_text, parse_amount, sha256_text, stable_id, strip_html,
)
from database.models import (
    Award, CollectionRun, DedupMatch, Department, IngestState, Institution,
    Partnership, Project, ProjectClassification, ProjectInstitution, RawRecord,
    RecordEvidence, ResearchCentre, Researcher, ResearcherProject, ReviewQueue, Source,
)

log = logging.getLogger("ccrf.repository")

_UNIVERSITY_ALIASES = {}
for _inst in institution_config():
    for _alias in [_inst["name"], _inst.get("name_fr"), *_inst.get("aliases", [])]:
        if _alias:
            _UNIVERSITY_ALIASES[normalize_text(_alias)] = _inst


class Repository:
    GROUP_BY_SOURCE = {s["id"]: s for s in all_sources()}

    def __init__(self, session: Session):
        self.s = session
        self._institution_cache: dict[str, str] = {}

    # ------------------------------------------------------------------
    # Registry and runs
    # ------------------------------------------------------------------
    def sync_sources(self) -> int:
        count = 0
        for src in all_sources():
            obj = self.s.get(Source, src["id"])
            years = [
                d.get("earliest_year") for d in src.get("datasets", []) if d.get("earliest_year")
            ]
            latest = [
                d.get("latest_year") for d in src.get("datasets", []) if d.get("latest_year")
            ]
            if obj is None:
                obj = Source(source_id=src["id"])
                self.s.add(obj)
            obj.group_code = src.get("group_code", "")
            obj.group_label = src.get("group_label")
            obj.name = src.get("name", src["id"])
            obj.name_fr = src.get("name_fr")
            obj.acronym = src.get("acronym")
            obj.website = src.get("website")
            obj.access_method = src.get("access_method")
            obj.status = src.get("status")
            obj.earliest_year = min(years) if years else None
            obj.latest_year = max(latest) if latest else None
            obj.collector = src.get("collector")
            obj.evidence_level = src.get("evidence_level")
            obj.limitations = src.get("limitations")
            obj.notes = None
            count += 1
        self.s.flush()
        return count

    def start_run(self, source_id: str, mode: str) -> str:
        run_id = stable_id("run", source_id, datetime.utcnow().isoformat(), length=20)
        self.s.add(CollectionRun(run_id=run_id, source_id=source_id, mode=mode, status="running"))
        self.s.flush()
        return run_id

    def finish_run(self, run_id: str, *, status: str, stats: dict[str, Any] | None = None,
                   message: str | None = None, error: str | None = None) -> None:
        run = self.s.get(CollectionRun, run_id)
        if not run:
            return
        run.finished_at = datetime.utcnow()
        run.status = status
        run.message = message
        run.error = error
        if stats:
            run.records_seen = int(stats.get("seen", 0))
            run.records_kept = int(stats.get("kept", 0))
            run.records_failed = int(stats.get("failed", 0))
            run.assets_downloaded = int(stats.get("assets", 0))
        self.s.flush()

    def asset_processed(self, source_id: str, asset_key: str, content_hash: str | None = None) -> IngestState | None:
        stmt = select(IngestState).where(
            IngestState.source_id == source_id, IngestState.asset_key == asset_key
        )
        st = self.s.execute(stmt).scalar_one_or_none()
        if st and st.status == "done":
            if content_hash is None or st.content_hash == content_hash:
                return st
        return None

    def mark_asset(self, source_id: str, asset_key: str, *, status: str, content_hash: str | None = None,
                   seen: int = 0, kept: int = 0, message: str | None = None) -> None:
        stmt = select(IngestState).where(
            IngestState.source_id == source_id, IngestState.asset_key == asset_key
        )
        st = self.s.execute(stmt).scalar_one_or_none()
        if st is None:
            st = IngestState(source_id=source_id, asset_key=asset_key)
            self.s.add(st)
        st.status = status
        st.content_hash = content_hash
        st.rows_seen = seen
        st.rows_kept = kept
        st.processed_at = datetime.utcnow()
        st.message = message
        self.s.flush()

    # ------------------------------------------------------------------
    # Raw evidence
    # ------------------------------------------------------------------
    def save_raw(self, source_id: str, source_url: str, payload: dict,
                 locator: str | None = None, evidence_type: str = "structured_dataset") -> str:
        blob = json.dumps(payload, ensure_ascii=False, sort_keys=True, default=str)
        digest = sha256_text(blob)
        raw_id = stable_id("raw", source_id, digest)
        existing = self.s.get(RawRecord, raw_id)
        if existing:
            return raw_id
        self.s.add(RawRecord(
            raw_id=raw_id, source_id=source_id, source_url=source_url,
            record_locator=locator, content_hash=digest,
            payload=json.loads(blob),
            evidence_type=evidence_type,
        ))
        self.s.flush()
        return raw_id

    def add_evidence(self, entity_type: str, entity_id: str, *, source_id: str | None,
                     source_url: str | None, evidence_type: str, raw_id: str | None = None,
                     confidence: float | None = None, notes: str | None = None) -> str:
        ev_id = stable_id("ev", entity_type, entity_id, source_url, evidence_type)
        if self.s.get(RecordEvidence, ev_id):
            return ev_id
        self.s.add(RecordEvidence(
            evidence_id=ev_id, entity_type=entity_type, entity_id=entity_id,
            source_id=source_id, source_url=source_url, evidence_type=evidence_type,
            raw_id=raw_id, confidence=confidence, notes=notes,
        ))
        self.s.flush()
        return ev_id

    # ------------------------------------------------------------------
    # Institutions
    # ------------------------------------------------------------------
    def get_or_create_institution(self, name: str, *, province: str | None = None,
                                  city: str | None = None, website: str | None = None,
                                  institution_type: str = "university",
                                  source_id: str | None = None,
                                  country: str | None = None) -> str:
        raw_name = clean_text(name) or "Unknown institution"
        key = normalize_text(raw_name)
        if key in self._institution_cache:
            return self._institution_cache[key]
        cfg = _UNIVERSITY_ALIASES.get(key)
        canonical = cfg["name"] if cfg else raw_name
        inst_id = stable_id("inst", normalize_text(canonical))
        obj = self.s.get(Institution, inst_id)
        if obj is None:
            # fuzzy fallback against configured universities
            best_score, best = 0, None
            for alias, c in _UNIVERSITY_ALIASES.items():
                score = fuzz.token_set_ratio(key, alias)
                if score > best_score:
                    best_score, best = score, c
            if best and best_score >= 92:
                canonical = best["name"]
                inst_id = stable_id("inst", normalize_text(canonical))
                cfg = best
                obj = self.s.get(Institution, inst_id)
        if obj is None:
            obj = Institution(
                institution_id=inst_id, name=canonical,
                name_fr=(cfg or {}).get("name_fr"),
                aliases=(cfg or {}).get("aliases"),
                province=province or (cfg or {}).get("province"),
                city=city or (cfg or {}).get("city"),
                website=website or (cfg or {}).get("website"),
                institution_type=institution_type or (cfg or {}).get("type", "university"),
                source_id=source_id,
                country=country or "Canada",
            )
            self.s.add(obj)
            self.s.flush()
        else:
            if not obj.province and province:
                obj.province = province
            if not obj.website and website:
                obj.website = website
        self._institution_cache[key] = inst_id
        self._institution_cache[normalize_text(canonical)] = inst_id
        return inst_id

    def get_or_create_department(self, institution_id: str, name: str, url: str | None = None) -> str:
        clean = clean_text(name) or "Unknown department"
        dept_id = stable_id("dept", institution_id, normalize_text(clean))
        if not self.s.get(Department, dept_id):
            self.s.add(Department(department_id=dept_id, institution_id=institution_id, name=clean, url=url))
            self.s.flush()
        return dept_id

    def get_or_create_centre(self, name: str, institution_id: str | None, url: str | None = None,
                             description: str | None = None) -> str:
        centre_id = stable_id("ctr", normalize_text(name), institution_id)
        if not self.s.get(ResearchCentre, centre_id):
            self.s.add(ResearchCentre(centre_id=centre_id, institution_id=institution_id,
                                      name=clean_text(name) or name, url=url, description=description))
            self.s.flush()
        return centre_id

    # ------------------------------------------------------------------
    # Researchers
    # ------------------------------------------------------------------
    def upsert_researcher(self, full_name: str, *, institution_id: str | None = None,
                          academic_title: str | None = None, department: str | None = None,
                          profile_url: str | None = None, orcid: str | None = None,
                          research_interests: str | None = None, centre_id: str | None = None,
                          public_email: str | None = None, source_id: str | None = None,
                          verification_level: str = "C", confidence: float = 60.0,
                          first_name: str | None = None, last_name: str | None = None) -> str:
        name = clean_text(full_name)
        if not name:
            raise ValueError("researcher name required")
        orcid_clean = None
        if orcid:
            import re
            m = re.search(r"(\d{4}-\d{4}-\d{4}-\d{3}[\dX])", str(orcid))
            orcid_clean = m.group(1) if m else None
        if orcid_clean:
            existing = self.s.execute(select(Researcher).where(Researcher.orcid == orcid_clean)).scalar_one_or_none()
            if existing:
                self._merge_researcher(existing, institution_id, academic_title, department,
                                       profile_url, research_interests, centre_id, public_email,
                                       verification_level, confidence)
                return existing.researcher_id
        norm = normalize_text(name)
        stmt = select(Researcher).where(Researcher.name_normalized == norm)
        if institution_id:
            stmt = stmt.where(Researcher.institution_id == institution_id)
        existing = self.s.execute(stmt).scalars().first()
        if existing:
            self._merge_researcher(existing, institution_id, academic_title, department,
                                   profile_url, research_interests, centre_id, public_email,
                                   verification_level, confidence)
            return existing.researcher_id
        if not first_name or not last_name:
            from core.utils import split_name
            f, l = split_name(name)
            first_name, last_name = first_name or f, last_name or l
        res_id = stable_id("res", norm, institution_id or "")
        obj = Researcher(
            researcher_id=res_id, full_name=name, name_normalized=norm,
            first_name=first_name, last_name=last_name, academic_title=clean_text(academic_title),
            department=clean_text(department), institution_id=institution_id, orcid=orcid_clean,
            profile_url=profile_url, research_interests=clean_text(research_interests),
            centre_id=centre_id, public_email=public_email, source_id=source_id,
            verification_level=verification_level, confidence=confidence, dedup_group=res_id,
        )
        self.s.add(obj)
        self.s.flush()
        return res_id

    def _merge_researcher(self, obj: Researcher, institution_id, title, department, profile_url,
                          interests, centre_id, email, level, confidence) -> None:
        if not obj.institution_id and institution_id:
            obj.institution_id = institution_id
        if not obj.academic_title and title:
            obj.academic_title = clean_text(title)
        if not obj.department and department:
            obj.department = clean_text(department)
        if not obj.profile_url and profile_url:
            obj.profile_url = profile_url
        if not obj.research_interests and interests:
            obj.research_interests = clean_text(interests)
        if not obj.centre_id and centre_id:
            obj.centre_id = centre_id
        if not obj.public_email and email:
            obj.public_email = email
        if level and (obj.verification_level is None or level < obj.verification_level):
            obj.verification_level = level
        if confidence and (obj.confidence is None or confidence > float(obj.confidence)):
            obj.confidence = confidence

    # ------------------------------------------------------------------
    # Projects & awards
    # ------------------------------------------------------------------
    def upsert_project(self, identity_key: str, title: str, *, title_original: str | None = None,
                       title_en: str | None = None, title_fr: str | None = None,
                       abstract: str | None = None, description: str | None = None,
                       main_research_area: str | None = None,
                       start_date: date | None = None, end_date: date | None = None,
                       status: str | None = None, project_url: str | None = None,
                       source_id: str | None = None, verification_level: str = "A",
                       confidence: float = 90.0, notes: str | None = None,
                       raw_id: str | None = None) -> str:
        project_id = stable_id("prj", identity_key)
        obj = self.s.get(Project, project_id)
        clean_title = clean_text(title) or "Untitled project"
        norm_title = normalize_text(clean_title)
        if obj is None:
            obj = Project(
                project_id=project_id, title=clean_title, title_normalized=norm_title,
                title_original=clean_text(title_original) or clean_title,
                title_en=clean_text(title_en), title_fr=clean_text(title_fr),
                abstract=clean_text(abstract), description=clean_text(description),
                main_research_area=clean_text(main_research_area),
                start_date=start_date, end_date=end_date, status=status or "unknown",
                project_url=project_url, source_id=source_id, verification_level=verification_level,
                confidence=confidence, dedup_group=project_id, notes=notes, raw_id=raw_id,
            )
            self.s.add(obj)
        else:
            obj.last_seen = datetime.utcnow()
            if len(description or "") > len(obj.description or ""):
                obj.description = clean_text(description)
            if len(abstract or "") > len(obj.abstract or ""):
                obj.abstract = clean_text(abstract)
            if not obj.title_en and title_en:
                obj.title_en = clean_text(title_en)
            if not obj.title_fr and title_fr:
                obj.title_fr = clean_text(title_fr)
            if not obj.start_date and start_date:
                obj.start_date = start_date
            if not obj.end_date and end_date:
                obj.end_date = end_date
            if not obj.project_url and project_url:
                obj.project_url = project_url
            if verification_level and (obj.verification_level is None or verification_level < obj.verification_level):
                obj.verification_level = verification_level
            if confidence and (obj.confidence is None or confidence > float(obj.confidence)):
                obj.confidence = confidence
        self.s.flush()
        return project_id

    def get_project_by_identity(self, identity_key: str):
        return self.s.get(Project, stable_id("prj", identity_key))

    def upsert_award(self, *, project_id: str | None, agency: str, agency_source_id: str | None,
                     program: str | None, amount: Decimal | float | str | None,
                     currency: str | None = "CAD", award_year: int | None = None,
                     fiscal_year: int | None = None, start_date: date | None = None,
                     end_date: date | None = None, award_status: str | None = None,
                     amount_type: str | None = None, grant_identifier: str | None = None,
                     competition_identifier: str | None = None, source_url: str | None = None,
                     source_id: str | None = None, evidence_level: str = "A",
                     confidence: float = 90.0, amount_cad: float | None = None,
                     exchange_rate: float | None = None,
                     exchange_rate_date: date | None = None,
                     component_key: str | None = None,
                     award_key: str | None = None,
                     update_amount: bool = False) -> str | None:
        amt = parse_amount(amount)
        # An application can legitimately receive several award components in the
        # same fiscal year (e.g. a scholarship plus a prize, or staged payments).
        # The natural key therefore includes program and amount; the primary key
        # remains the idempotency guard.
        if award_key:
            award_id = stable_id("awd", award_key)
        else:
            award_id = stable_id("awd", agency_source_id or agency, grant_identifier or "",
                                 fiscal_year or award_year or "", amount_type or "award",
                                 program or "", str(amt) if amt is not None else "",
                                 component_key or "", project_id or "")
        existing = self.s.get(Award, award_id)
        if existing:
            if existing.amount is None and amt is not None:
                existing.amount = float(amt)
            if update_amount and amt is not None:
                existing.amount = float(amt)
            if existing.amount_cad is None and amount_cad is not None:
                existing.amount_cad = amount_cad
            return existing.award_id
        self.s.add(Award(
            award_id=award_id, project_id=project_id, agency=agency, agency_source_id=agency_source_id,
            program=clean_text(program), amount=float(amt) if amt is not None else None,
            currency=currency or "CAD", amount_cad=amount_cad,
            exchange_rate=exchange_rate, exchange_rate_date=exchange_rate_date,
            award_year=award_year, fiscal_year=fiscal_year, start_date=start_date,
            end_date=end_date, award_status=award_status, amount_type=amount_type or "award",
            component_key=clean_text(component_key),
            grant_identifier=clean_text(grant_identifier), competition_identifier=clean_text(competition_identifier),
            source_url=source_url, source_id=source_id, evidence_level=evidence_level,
            confidence=confidence,
        ))
        self.s.flush()
        return award_id

    def link_researcher_project(self, researcher_id: str, project_id: str, role: str, *,
                                is_pi: bool = False, is_co: bool = False,
                                role_evidence: str | None = None, confidence: float = 85.0,
                                source_id: str | None = None) -> None:
        stmt = select(ResearcherProject).where(
            ResearcherProject.researcher_id == researcher_id,
            ResearcherProject.project_id == project_id,
            ResearcherProject.role == role,
        )
        if self.s.execute(stmt).scalar_one_or_none():
            return
        self.s.add(ResearcherProject(
            researcher_id=researcher_id, project_id=project_id, role=role,
            is_pi=is_pi, is_co_investigator=is_co, role_evidence=role_evidence,
            confidence=confidence, source_id=source_id,
        ))
        self.s.flush()

    def link_project_institution(self, project_id: str, institution_id: str,
                                 relationship_type: str = "host", confidence: float = 90.0,
                                 source_id: str | None = None) -> None:
        stmt = select(ProjectInstitution).where(
            ProjectInstitution.project_id == project_id,
            ProjectInstitution.institution_id == institution_id,
        )
        if self.s.execute(stmt).scalar_one_or_none():
            return
        self.s.add(ProjectInstitution(
            project_id=project_id, institution_id=institution_id,
            relationship_type=relationship_type, confidence=confidence, source_id=source_id,
        ))
        self.s.flush()

    def add_partnership(self, partner_name: str, project_id: str | None, *,
                        partner_type: str | None = None, relationship_type: str | None = None,
                        contribution_amount: Decimal | float | str | None = None,
                        currency: str | None = "CAD",
                        contribution_status: str | None = None, source_url: str | None = None,
                        source_id: str | None = None, announcement_date: date | None = None,
                        duration: str | None = None, description: str | None = None,
                        evidence_level: str = "C") -> str:
        name = clean_text(partner_name) or "Unknown partner"
        amt = parse_amount(contribution_amount)
        pid = stable_id("ptn", normalize_text(name), project_id or "", relationship_type or "")
        if self.s.get(Partnership, pid):
            return pid
        self.s.add(Partnership(
            partnership_id=pid, partner_name=name, partner_type=partner_type,
            project_id=project_id, relationship_type=relationship_type,
            contribution_amount=float(amt) if amt is not None else None,
            currency=currency, contribution_status=contribution_status,
            source_url=source_url, source_id=source_id, announcement_date=announcement_date,
            duration=duration, description=clean_text(description), evidence_level=evidence_level,
        ))
        self.s.flush()
        return pid

    # ------------------------------------------------------------------
    # Classification
    # ------------------------------------------------------------------
    def upsert_classification(self, project_id: str, result, taxonomy_version: str = "1.0") -> None:
        stmt = select(ProjectClassification).where(
            ProjectClassification.project_id == project_id,
            ProjectClassification.taxonomy_version == taxonomy_version,
        )
        obj = self.s.execute(stmt).scalar_one_or_none()
        payload = result.as_dict() if hasattr(result, "as_dict") else dict(result)
        if obj is None:
            obj = ProjectClassification(project_id=project_id, taxonomy_version=taxonomy_version)
            self.s.add(obj)
        obj.main_category = payload.get("main_category")
        obj.secondary_categories = payload.get("secondary_categories") or []
        obj.matched_keywords = payload.get("matched_keywords") or []
        obj.relevance_score = payload.get("relevance_score")
        obj.classification_method = payload.get("method")
        obj.verification_status = payload.get("verification_status")
        self.s.flush()

    # ------------------------------------------------------------------
    # Review / dedup
    # ------------------------------------------------------------------
    def queue_review(self, entity_type: str, entity_id: str, reason: str) -> None:
        exists = self.s.execute(
            select(ReviewQueue).where(ReviewQueue.entity_type == entity_type,
                                      ReviewQueue.entity_id == entity_id,
                                      ReviewQueue.status == "pending")
        ).scalar_one_or_none()
        if not exists:
            self.s.add(ReviewQueue(entity_type=entity_type, entity_id=entity_id, reason=reason))
            self.s.flush()

    def add_dedup_match(self, entity_type: str, a: str, b: str, score: float,
                        decision: str, evidence: str | None = None) -> None:
        exists = self.s.execute(
            select(DedupMatch).where(DedupMatch.entity_type == entity_type,
                                     DedupMatch.entity_a == a, DedupMatch.entity_b == b)
        ).scalar_one_or_none()
        if exists:
            return
        self.s.add(DedupMatch(entity_type=entity_type, entity_a=a, entity_b=b,
                              score=score, decision=decision, evidence=evidence))
        self.s.flush()

    # ------------------------------------------------------------------
    # Stats
    # ------------------------------------------------------------------
    def counts(self) -> dict[str, int]:
        out = {}
        for model, key in [(Project, "projects"), (Researcher, "researchers"), (Award, "awards"),
                           (Institution, "institutions"), (Partnership, "partnerships"),
                           (RawRecord, "raw_records")]:
            out[key] = self.s.execute(select(func.count()).select_from(model)).scalar_one()
        return out

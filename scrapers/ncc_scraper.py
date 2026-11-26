"""National Cybersecurity Consortium funded projects collector (Group C).

The NCC publishes one HTML page per competition year. Each funded project is an
accordion item containing

* a summary line with the project title,
* a three-column table (Recipient / Collaborators / Committed Funds),
* an optional "Project Description" block.

There is no machine-readable export, so the pages are parsed with BeautifulSoup
and a copy of every page is stored under ``data/raw/ncc`` for provenance.
"""
from __future__ import annotations

import logging
import re

from bs4 import BeautifulSoup

from core.utils import clean_text, parse_amount, stable_id
from database.repository import Repository
from processing.classification import get_classifier
from scrapers.base import BaseScraper

log = logging.getLogger("ccrf.ncc")

AGENCY = "National Cybersecurity Consortium"
PAGES = {
    2023: "https://ncc-cnc.ca/2023-funded-projects-national-cybersecurity-consortium/",
    2024: "https://ncc-cnc.ca/2024-funded-projects-national-cybersecurity-consortium/",
    2025: "https://ncc-cnc.ca/2025-funded-projects/",
}
_ZERO_WIDTH = dict.fromkeys(map(ord, "\u200b\u200c\u200d\ufeff"), None)
_PROVINCES = {
    "AB", "BC", "MB", "NB", "NL", "NS", "NT", "NU", "ON", "PE", "QC", "SK", "YT",
}
_SKIP_HEADINGS = ("project description", "join our mailing list")


def _clean(value) -> str:
    return clean_text(str(value or "").translate(_ZERO_WIDTH))


def _split_lines(cell) -> list[str]:
    text = cell.get_text("\n", strip=True).translate(_ZERO_WIDTH)
    return [line.strip(" \t•-–—") for line in text.splitlines() if line.strip(" \t•-–—")]


def _parse_recipient(raw: str) -> tuple[str, str | None, str | None]:
    """Return (name, city, province) from strings like ``Org, City, ON``."""
    text = _clean(raw)
    parts = [p.strip() for p in text.split(",") if p.strip()]
    if not parts:
        return text, None, None
    name = parts[0]
    province = city = None
    if len(parts) >= 2:
        tail = parts[-1].split()
        if tail and tail[-1].upper() in _PROVINCES:
            province = tail[-1].upper()
            if len(parts) >= 3:
                city = parts[-2]
            elif len(tail) > 1:
                city = " ".join(tail[:-1])
        else:
            city = parts[-1]
    return name, city, province


def _institution_type(name: str) -> str:
    low = name.lower()
    if "universit" in low or "university" in low or "institute of technology" in low:
        return "university"
    if "college" in low or "polytechn" in low:
        return "college"
    if any(k in low for k in ("centre", "center", "institute", "research")):
        return "research_centre"
    return "company"


class NCCScraper(BaseScraper):
    source_id = "ncc"

    def collect(self, repo: Repository) -> None:
        years = sorted(PAGES)
        wanted = self.year_filter(years)
        self.stats["message"] = str({"years": years, "selected": wanted, "pages": len(wanted)})
        log.info("NCC inventory: %s (%d pages)", years, len(wanted))

        for year in wanted:
            url = PAGES[year]
            try:
                html = self.http.get_text(url)
            except Exception as exc:  # noqa: BLE001
                self.note_failed()
                log.warning("NCC %s page failed: %s", year, exc)
                repo.mark_asset(self.source_id, f"FY{year}_page", status="failed", message=str(exc))
                repo.s.commit()
                continue
            path = self.asset_path(f"{year}_funded_projects.html")
            path.write_text(html, encoding="utf-8")
            try:
                projects = self._parse_page(html, year)
                if not projects:
                    raise ValueError("no project accordions found")
                self._process_projects(repo, year, url, projects)
                self.note_asset()
                repo.mark_asset(self.source_id, f"FY{year}_page", status="done",
                                content_hash=stable_id("html", html), seen=len(projects),
                                kept=len(projects))
                repo.s.commit()
            except Exception as exc:  # noqa: BLE001
                repo.s.rollback()
                self.note_failed()
                log.exception("NCC %s failed: %s", year, exc)
                repo.mark_asset(self.source_id, f"FY{year}_page", status="failed", message=str(exc))
                repo.s.commit()

    # ------------------------------------------------------------------
    def _parse_page(self, html: str, year: int) -> list[dict]:
        soup = BeautifulSoup(html, "lxml")
        projects: list[dict] = []
        current_program: str | None = None
        for element in soup.find_all(["h2", "details"]):
            if element.name == "h2":
                text = _clean(element.get_text(" ", strip=True))
                low = text.lower()
                if not text or any(skip in low for skip in _SKIP_HEADINGS):
                    continue
                current_program = text
                continue
            item = self._parse_item(element, year, current_program)
            if item:
                projects.append(item)
        return projects

    def _parse_item(self, details, year: int, program: str | None) -> dict | None:
        summary = details.find("summary")
        title = _clean(summary.get_text(" ", strip=True)) if summary else ""
        table = details.find("table")
        if not title or table is None:
            return None
        rows = table.find_all("tr")
        if len(rows) < 2:
            return None
        cells = rows[1].find_all(["td", "th"])
        if len(cells) < 3:
            return None
        recipient_raw = _clean(cells[0].get_text(" ", strip=True))
        collaborators = [c for c in _split_lines(cells[1]) if c]
        funds_raw = _clean(cells[2].get_text(" ", strip=True))
        description = self._description(details)
        return {
            "title": title, "program": program, "recipient_raw": recipient_raw,
            "collaborators": collaborators, "funds_raw": funds_raw,
            "description": description,
        }

    @staticmethod
    def _description(details) -> str:
        heading = None
        for candidate in details.find_all(["h2", "h3", "h4"]):
            if "project description" in _clean(candidate.get_text(" ", strip=True)).lower():
                heading = candidate
                break
        if heading is None:
            return ""
        started = False
        parts: list[str] = []
        for node in details.descendants:
            if not started:
                if node is heading:
                    started = True
                continue
            if getattr(node, "name", None) != "p":
                continue
            if node.find_parent("table") is not None:
                continue
            text = _clean(node.get_text(" ", strip=True))
            if text and text not in parts:
                parts.append(text)
        return " ".join(parts)

    # ------------------------------------------------------------------
    def _process_projects(self, repo: Repository, year: int, url: str,
                          projects: list[dict]) -> None:
        classifier = get_classifier()
        for item in projects:
            self.note_seen()
            title = item["title"]
            description = item["description"]
            program = item["program"] or "NCC funded projects"
            haystack = " ".join(p for p in (title, description, program) if p)
            result = classifier.classify(title, description, extra=program)
            if not result.is_relevant:
                # The NCC only funds cybersecurity projects, so every listed
                # project is in scope even when the published wording lacks a
                # taxonomy term (for example a bare acronym title).
                result.is_relevant = True
                result.method = f"{result.method}+source_program"
                result.verification_status = "source_verified"
                result.main_category = result.main_category or "emerging"
                result.relevance_score = max(result.relevance_score, 1.0)
                if not result.matched_keywords:
                    result.matched_keywords = [program]

            name, city, province = _parse_recipient(item["recipient_raw"])
            if not name:
                continue
            slug = stable_id("nccslug", title.lower())
            identity = f"ncc:{year}:{slug}"
            raw_id = repo.save_raw(
                self.source_id, url,
                {"year": year, "program": program, "title": title,
                 "recipient": item["recipient_raw"], "collaborators": item["collaborators"],
                 "committed_funds": item["funds_raw"], "description": description},
                locator=identity,
            )
            project_id = repo.upsert_project(
                identity, title, title_original=title, description=description,
                main_research_area=program, status="awarded", project_url=url,
                source_id=self.source_id, verification_level="A", confidence=97.0,
                raw_id=raw_id,
                notes=f"NCC {year} funded-project listing; funding is a committed amount.",
            )
            repo.upsert_classification(project_id, result)

            institution_id = repo.get_or_create_institution(
                name, city=city, province=province, country="Canada",
                institution_type=_institution_type(name), source_id=self.source_id,
            )
            repo.link_project_institution(project_id, institution_id, "recipient",
                                          confidence=97.0, source_id=self.source_id)

            amount = parse_amount(item["funds_raw"])
            if amount is not None:
                repo.upsert_award(
                    project_id=project_id, agency=AGENCY, agency_source_id=self.source_id,
                    program=program, amount=amount, currency="CAD", award_year=year,
                    fiscal_year=year, amount_type="committed", source_url=url,
                    source_id=self.source_id, evidence_level="A", confidence=97.0,
                    component_key=f"{year}:committed", grant_identifier=identity,
                )
            for collaborator in item["collaborators"]:
                repo.add_partnership(
                    collaborator, project_id, partner_type="collaborator",
                    relationship_type="collaborator", contribution_status="not_disclosed",
                    source_url=url, source_id=self.source_id, evidence_level="A",
                )
            repo.add_evidence("project", project_id, source_id=self.source_id,
                              source_url=url, evidence_type="html_listing",
                              raw_id=raw_id, confidence=97.0)
            self.note_kept()

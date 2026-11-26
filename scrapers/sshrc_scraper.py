"""SSHRC expenditures open data collector (Group A).

Source: SSHRC's Expenditures File (CKAN ``b4e2b302-9bc6-4b33-b880-6496f8cef0f1``).
Annual payments, partner and co-applicant tables from fiscal 1998 onward.

The published resource URLs mix ``http`` and ``https`` and several historical
naming conventions. Browsers reach the files over HTTPS, so each URL is
normalised to HTTPS before download; a Wayback Machine snapshot is used as a
fallback when the live host is unavailable.
"""
from __future__ import annotations

import itertools
import logging
import re

from core.utils import clean_text, guess_language, parse_amount
from database.repository import Repository
from processing.classification import get_classifier
from scrapers.base import BaseScraper
from scrapers.columns import ColumnMap
from scrapers.datasets import ckan_package, download_many, wayback_snapshot

log = logging.getLogger("ccrf.sshrc")

DATASET_ID = "b4e2b302-9bc6-4b33-b880-6496f8cef0f1"
AGENCY = "Social Sciences and Humanities Research Council of Canada"
AGENCY_SHORT = "SSHRC"
_YEAR_RE = re.compile(r"(19|20)\d{2}")


def _to_int(value) -> int | None:
    text = clean_text(value)
    if not text:
        return None
    m = re.search(r"\d{4}", text)
    return int(m.group(0)) if m else None


def _https(url: str) -> str:
    return "https://" + url.split("://", 1)[-1]


def _safe_filename(url: str) -> str:
    name = url.rsplit("/", 1)[-1] or "file.csv"
    return re.sub(r"[^A-Za-z0-9._-]+", "_", name)


def _identity_key(file_number: str | None, record_key: str | None, fiscal_year: int | None) -> str | None:
    """SSHRC links tables through ``cle`` before 2020 and ``File Number`` after.

    ``cle`` is only unique within a fiscal year, so old-style identities include
    the year; modern File Numbers are stable across years.
    """
    if file_number:
        return f"sshrc:{file_number}"
    if record_key:
        return f"sshrc:{fiscal_year or 'na'}:{record_key}"
    return None


class SSHRCScraper(BaseScraper):
    source_id = "sshrc"

    # ------------------------------------------------------------------
    def collect(self, repo: Repository) -> None:
        package = ckan_package(self.http, DATASET_ID)
        assets = self._inventory(package)
        if not assets:
            raise RuntimeError("SSHRC CKAN package contained no recognised resources")

        years = sorted({a["year"] for a in assets})
        wanted = set(self.year_filter(years))
        assets = [a for a in assets if a["year"] in wanted]
        missing = [f"{y}:{k}" for y in sorted(wanted) for k in ("payment", "coapp", "partner")
                   if not any(a["year"] == y and a["kind"] == k for a in assets)]
        self.stats["message"] = str({"years": [min(years), max(years)], "selected": sorted(wanted),
                                      "resources": len(assets), "missing_slots": missing})
        log.info("SSHRC inventory: %s-%s, %d resources, missing=%s",
                 min(years), max(years), len(assets), missing or "none")

        download_items = [(a["url"], self.asset_path(f"{a['year']}_{a['kind']}_{a['filename']}"))
                          for a in assets]
        results = {r["url"]: r for r in download_many(
            self.http, download_items, workers=int(self.options.get("workers") or 8),
            force=bool(self.options.get("refresh")), min_bytes=100,
        )}

        for year in sorted({a["year"] for a in assets}):
            for kind in ("payment", "coapp", "partner"):
                asset = next((a for a in assets if a["year"] == year and a["kind"] == kind), None)
                if asset is None:
                    continue
                result = results.get(asset["url"], {})
                if not result.get("ok"):
                    self.note_failed()
                    log.warning("SSHRC FY%s %s download failed: %s", year, kind,
                                result.get("error"))
                    repo.mark_asset(self.source_id, asset["key"], status="failed",
                                    message=result.get("error", "download failed"))
                    repo.s.commit()
                    continue
                try:
                    self._process_asset(repo, asset, result)
                    repo.s.commit()
                except Exception as exc:  # noqa: BLE001
                    repo.s.rollback()
                    self.note_failed()
                    log.exception("SSHRC FY%s %s failed: %s", year, kind, exc)
                    repo.mark_asset(self.source_id, asset["key"], status="failed",
                                    content_hash=result.get("sha256"), message=str(exc))
                    repo.s.commit()

    # ------------------------------------------------------------------
    def _inventory(self, package: dict) -> list[dict]:
        found: dict[tuple[int, str], dict] = {}
        for resource in package.get("resources", []):
            name = (resource.get("name") or "").strip()
            url = (resource.get("url") or "").strip()
            low_name, low_url = name.lower(), url.lower()
            if not url or "definition" in low_name or "definition" in low_url:
                continue
            if "partner" in low_name or "partner" in low_url:
                kind = "partner"
            elif "co-app" in low_name or "co-app" in low_url or "co_app" in low_url:
                kind = "coapp"
            elif ("payment" in low_name or "award" in low_name or "expenditure" in low_url
                  or "expenditure" in low_name):
                kind = "payment"
            else:
                continue
            match = _YEAR_RE.search(name) or _YEAR_RE.search(url)
            if not match:
                continue
            year = int(match.group(0))
            key = (year, kind)
            if key in found:
                continue
            filename = _safe_filename(url)
            found[key] = {
                "year": year, "kind": kind, "name": name, "url": _https(url),
                "filename": filename, "key": f"FY{year}_{kind}_{filename}",
            }
        return sorted(found.values(), key=lambda a: (a["year"], a["kind"]))

    # ------------------------------------------------------------------
    def _process_asset(self, repo: Repository, asset: dict, result: dict) -> None:
        digest = result.get("sha256")
        if repo.asset_processed(self.source_id, asset["key"], digest):
            log.info("SSHRC FY%s %s already processed", asset["year"], asset["kind"])
            return
        handler = {"payment": self._process_payments, "coapp": self._process_coapplicants,
                   "partner": self._process_partners}[asset["kind"]]
        seen, kept = handler(repo, asset, result["path"])
        self.note_asset()
        repo.mark_asset(self.source_id, asset["key"], status="done", content_hash=digest,
                        seen=seen, kept=kept)
        log.info("SSHRC FY%s %s: %d rows, %d kept", asset["year"], asset["kind"], seen, kept)

    def _rows(self, path):
        stream = self.stream_rows(path)
        try:
            first = next(stream)
        except StopIteration:
            return None, []
        return ColumnMap(first.keys()), itertools.chain([first], stream)

    # ------------------------------------------------------------------
    def _process_payments(self, repo: Repository, asset: dict, path) -> tuple[int, int]:
        columns, rows = self._rows(path)
        if columns is None:
            return 0, 0
        if "title" not in columns or "applicant_name" not in columns:
            raise ValueError(f"Unrecognised SSHRC payment columns: {columns.describe()}")
        classifier = get_classifier()
        seen = kept = 0
        for row in rows:
            seen += 1
            self.note_seen()
            title = clean_text(columns.get(row, "title"))
            if not title:
                continue
            keywords = clean_text(columns.get(row, "keywords"))
            program = clean_text(columns.get(row, "program"))
            discipline = clean_text(columns.get(row, "discipline"))
            main_discipline = clean_text(columns.get(row, "main_discipline"))
            area = clean_text(columns.get(row, "area_of_research"))
            extra = " ".join(p for p in (program, discipline, main_discipline, area) if p)

            haystack = " ".join(p for p in (title, keywords, extra) if p)
            if not classifier.may_match_any(haystack):
                continue
            result = classifier.classify(title, None, keywords, extra=extra)
            if not result.is_relevant:
                continue

            file_number = clean_text(columns.get(row, "file_number"))
            record_key = clean_text(columns.get(row, "record_key"))
            fiscal_year = _to_int(columns.get(row, "fiscal_year"))
            identity = _identity_key(file_number, record_key, fiscal_year)
            if not identity:
                continue
            raw_id = repo.save_raw(self.source_id, asset["url"], row, locator=identity)
            lang = guess_language(title)
            project_id = repo.upsert_project(
                identity, title, title_original=title,
                title_en=title if lang == "en" else None,
                title_fr=title if lang == "fr" else None,
                main_research_area=area or main_discipline or discipline,
                status="awarded", source_id=self.source_id,
                verification_level="A", confidence=96.0, raw_id=raw_id,
            )
            repo.upsert_classification(project_id, result)

            competition_year = _to_int(columns.get(row, "competition_year")) or fiscal_year
            repo.upsert_award(
                project_id=project_id, agency=AGENCY, agency_source_id=self.source_id,
                program=program, amount=parse_amount(columns.get(row, "amount")),
                currency="CAD", award_year=competition_year, fiscal_year=fiscal_year,
                amount_type="payment", grant_identifier=file_number,
                competition_identifier=str(competition_year) if competition_year else None,
                source_url=asset["url"], source_id=self.source_id,
                evidence_level="A", confidence=96.0, component_key=record_key,
            )

            applicant = clean_text(columns.get(row, "applicant_name"))
            institution_name = (clean_text(columns.get(row, "institution"))
                                or clean_text(columns.get(row, "institution_fr")))
            institution_id = None
            if institution_name:
                institution_id = repo.get_or_create_institution(
                    institution_name,
                    province=clean_text(columns.get(row, "province_en")),
                    source_id=self.source_id,
                )
                repo.link_project_institution(project_id, institution_id, "host",
                                              confidence=96.0, source_id=self.source_id)
            if applicant:
                role_text = (clean_text(columns.get(row, "role")) or "").lower()
                is_co = "co" in role_text and "applicant" in role_text
                researcher_id = repo.upsert_researcher(
                    applicant, institution_id=institution_id,
                    department=main_discipline or discipline,
                    source_id=self.source_id, verification_level="B", confidence=84.0,
                )
                repo.link_researcher_project(
                    researcher_id, project_id,
                    "Co-applicant" if is_co else "Applicant",
                    is_pi=not is_co, is_co=is_co, confidence=92.0,
                    role_evidence="SSHRC expenditures open data",
                    source_id=self.source_id,
                )
            repo.add_evidence("project", project_id, source_id=self.source_id,
                              source_url=asset["url"], evidence_type="open_data_row",
                              raw_id=raw_id, confidence=96.0)
            kept += 1
            self.note_kept()
        return seen, kept

    # ------------------------------------------------------------------
    def _process_coapplicants(self, repo: Repository, asset: dict, path) -> tuple[int, int]:
        columns, rows = self._rows(path)
        if columns is None:
            return 0, 0
        if "coapp_name" not in columns:
            raise ValueError(f"Unrecognised SSHRC co-applicant columns: {columns.describe()}")
        seen = kept = 0
        for row in rows:
            seen += 1
            self.note_seen()
            file_number = clean_text(columns.get(row, "file_number"))
            record_key = clean_text(columns.get(row, "record_key"))
            fiscal_year = _to_int(columns.get(row, "fiscal_year"))
            name = clean_text(columns.get(row, "coapp_name"))
            identity = _identity_key(file_number, record_key, fiscal_year)
            if not identity or not name:
                continue
            project = repo.get_project_by_identity(identity)
            if project is None:
                continue
            institution_name = clean_text(columns.get(row, "coapp_institution"))
            institution_id = None
            if institution_name:
                institution_id = repo.get_or_create_institution(
                    institution_name,
                    province=clean_text(columns.get(row, "province_en")),
                    source_id=self.source_id,
                )
            raw_id = repo.save_raw(self.source_id, asset["url"], row, locator=file_number)
            researcher_id = repo.upsert_researcher(
                name, institution_id=institution_id, source_id=self.source_id,
                verification_level="B", confidence=82.0,
            )
            repo.link_researcher_project(
                researcher_id, project.project_id, "Co-applicant",
                is_co=True, confidence=90.0, source_id=self.source_id,
                role_evidence="SSHRC co-applicants open data",
            )
            kept += 1
            self.note_kept()
        return seen, kept

    # ------------------------------------------------------------------
    def _process_partners(self, repo: Repository, asset: dict, path) -> tuple[int, int]:
        columns, rows = self._rows(path)
        if columns is None:
            return 0, 0
        if "partner_institution" not in columns and "coapp_institution" not in columns:
            raise ValueError(f"Unrecognised SSHRC partner columns: {columns.describe()}")
        seen = kept = 0
        for row in rows:
            seen += 1
            self.note_seen()
            file_number = clean_text(columns.get(row, "file_number"))
            record_key = clean_text(columns.get(row, "record_key"))
            fiscal_year = _to_int(columns.get(row, "fiscal_year"))
            partner = (clean_text(columns.get(row, "partner_institution"))
                       or clean_text(columns.get(row, "coapp_institution")))
            identity = _identity_key(file_number, record_key, fiscal_year)
            if not identity or not partner:
                continue
            project = repo.get_project_by_identity(identity)
            if project is None:
                continue
            repo.save_raw(self.source_id, asset["url"], row, locator=identity)
            repo.add_partnership(
                partner, project.project_id,
                partner_type=clean_text(columns.get(row, "partner_type")),
                relationship_type="partner", contribution_status="not_disclosed",
                source_url=asset["url"], source_id=self.source_id, evidence_level="A",
            )
            kept += 1
            self.note_kept()
        return seen, kept

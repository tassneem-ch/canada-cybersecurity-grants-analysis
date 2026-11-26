"""NSERC awards open data collector (Group A).

Source: NSERC's Awards Data, published as annual CSV files through the
Government of Canada Open Data CKAN API. Covers fiscal years 1991 onward with
three linked tables per year: awards (expenditures), co-applicants and partners.

The full CSV series is retained byte-for-byte under ``data/raw/nserc``. Parsed
records are screened with the cybersecurity taxonomy so that only relevant
projects enter the processed database; the raw files allow re-screening with an
updated taxonomy at any time.
"""
from __future__ import annotations

import itertools
import logging
import re
from typing import Iterable

from core.utils import clean_text, guess_language, parse_amount, strip_html
from database.repository import Repository
from processing.classification import get_classifier
from scrapers.base import BaseScraper
from scrapers.columns import ColumnMap
from scrapers.datasets import ckan_package, download_many

log = logging.getLogger("ccrf.nserc")

DATASET_ID = "c1b0f627-8c29-427c-ab73-33968ad9176e"
AGENCY = "Natural Sciences and Engineering Research Council of Canada"
AGENCY_SHORT = "NSERC"
_YEAR_RE = re.compile(r"(19|20)\d{2}")


def _to_int(value) -> int | None:
    text = clean_text(value)
    if not text:
        return None
    m = re.search(r"\d{4}", text)
    return int(m.group(0)) if m else None


class NSERCScraper(BaseScraper):
    source_id = "nserc"

    # ------------------------------------------------------------------
    def collect(self, repo: Repository) -> None:
        package = ckan_package(self.http, DATASET_ID)
        assets = self._inventory(package)
        if not assets:
            raise RuntimeError("NSERC CKAN package contained no recognised award resources")

        years = sorted({a["year"] for a in assets})
        wanted = set(self.year_filter(years))
        assets = [a for a in assets if a["year"] in wanted]
        self._report_inventory(assets, years, wanted)

        downloads = download_many(
            self.http,
            [(a["url"], self.asset_path(f"{a['year']}_{a['kind']}_{a['filename']}")) for a in assets],
            workers=int(self.options.get("workers") or 12),
            force=bool(self.options.get("refresh")),
            min_bytes=500,
        )
        results = {r["url"]: r for r in downloads}

        for year in sorted({a["year"] for a in assets}):
            for kind in ("award", "coapp", "partner"):
                asset = next((a for a in assets if a["year"] == year and a["kind"] == kind), None)
                if asset is None:
                    log.warning("NSERC FY%s: no %s file published", year, kind)
                    continue
                result = results.get(asset["url"], {})
                if not result.get("ok"):
                    self.note_failed()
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
                    log.exception("NSERC FY%s %s failed: %s", year, kind, exc)
                    repo.mark_asset(self.source_id, asset["key"], status="failed",
                                    content_hash=result.get("sha256"), message=str(exc))
                    repo.s.commit()

    # ------------------------------------------------------------------
    # Inventory
    # ------------------------------------------------------------------
    def _inventory(self, package: dict) -> list[dict]:
        found: dict[tuple[int, str], dict] = {}
        for resource in package.get("resources", []):
            name = (resource.get("name") or "").strip()
            url = resource.get("url") or ""
            low_name, low_url = name.lower(), url.lower()
            if "definition" in low_name or "definition" in low_url or not url.lower().endswith((".csv", ".xls", ".xlsx")):
                continue
            if "partner" in low_url or "partner" in low_name:
                kind = "partner"
            elif "co-app" in low_url or "coapp" in low_url.replace("-", "") or "co-applicant" in low_name:
                kind = "coapp"
            elif "award" in low_name or "expenditure" in low_url or "award" in low_url:
                kind = "award"
            else:
                continue
            match = _YEAR_RE.search(name) or _YEAR_RE.search(url)
            if not match:
                continue
            year = int(match.group(0))
            key = (year, kind)
            if key in found:
                continue
            filename = url.rsplit("/", 1)[-1] or f"{year}_{kind}.csv"
            found[key] = {
                "year": year, "kind": kind, "name": name, "url": url,
                "filename": filename, "key": f"FY{year}_{kind}_{filename}",
            }
        return sorted(found.values(), key=lambda a: (a["year"], a["kind"]))

    def _report_inventory(self, assets: list[dict], years: list[int], wanted: set[int]) -> None:
        present = {(a["year"], a["kind"]) for a in assets}
        missing = [f"{y}:{k}" for y in sorted(wanted) for k in ("award", "coapp", "partner")
                   if (y, k) not in present]
        summary = {
            "dataset_years": [min(years), max(years)] if years else None,
            "selected_years": sorted(wanted),
            "resources": len(assets),
            "missing_resource_slots": missing,
        }
        self.stats["message"] = str(summary)
        log.info("NSERC inventory: %s years %s-%s, %d resources, missing=%s",
                 len(years), min(years) if years else "?", max(years) if years else "?",
                 len(assets), missing or "none")

    # ------------------------------------------------------------------
    # Dispatch
    # ------------------------------------------------------------------
    def _process_asset(self, repo: Repository, asset: dict, result: dict) -> None:
        digest = result.get("sha256")
        if repo.asset_processed(self.source_id, asset["key"], digest):
            log.info("NSERC FY%s %s already processed (%s)", asset["year"], asset["kind"], digest[:12])
            return
        path = result["path"]
        handler = {
            "award": self._process_awards,
            "coapp": self._process_coapplicants,
            "partner": self._process_partners,
        }[asset["kind"]]
        seen, kept = handler(repo, asset, path)
        self.note_asset()
        repo.mark_asset(self.source_id, asset["key"], status="done", content_hash=digest,
                        seen=seen, kept=kept)
        log.info("NSERC FY%s %s: %d rows, %d kept", asset["year"], asset["kind"], seen, kept)

    def _rows(self, path) -> tuple[ColumnMap | None, Iterable[dict]]:
        stream = self.stream_rows(path)
        try:
            first = next(stream)
        except StopIteration:
            return None, []
        columns = ColumnMap(first.keys())
        return columns, itertools.chain([first], stream)

    # ------------------------------------------------------------------
    # Awards
    # ------------------------------------------------------------------
    def _process_awards(self, repo: Repository, asset: dict, path) -> tuple[int, int]:
        columns, rows = self._rows(path)
        if columns is None:
            return 0, 0
        if "application_id" not in columns or "title" not in columns:
            raise ValueError(f"Unrecognised award columns: {columns.describe()}")
        classifier = get_classifier()
        seen = kept = 0
        for row in rows:
            seen += 1
            self.note_seen()
            app_id = clean_text(columns.get(row, "application_id"))
            title = clean_text(columns.get(row, "title"))
            if not app_id or not title:
                continue
            summary = clean_text(columns.get(row, "summary"))
            keywords = clean_text(columns.get(row, "keywords"))
            area = clean_text(columns.get(row, "area"))
            subject = clean_text(columns.get(row, "subject"))
            extra = " ".join(p for p in (area, subject) if p)

            haystack = " ".join(p for p in (title, summary, keywords, extra) if p)
            if not classifier.may_match_any(haystack):
                continue
            result = classifier.classify(title, summary, keywords, extra=extra)
            if not result.is_relevant:
                continue

            raw_id = repo.save_raw(self.source_id, asset["url"], row, locator=app_id)
            lang = guess_language(title)
            project_id = repo.upsert_project(
                f"nserc:{app_id}", title,
                title_original=title,
                title_en=title if lang == "en" else None,
                title_fr=title if lang == "fr" else None,
                abstract=strip_html(summary) if summary else None,
                main_research_area=area,
                status="awarded",
                source_id=self.source_id,
                verification_level="A",
                confidence=97.0,
                raw_id=raw_id,
            )
            repo.upsert_classification(project_id, result)

            fiscal_year = _to_int(columns.get(row, "fiscal_year"))
            award_year = _to_int(columns.get(row, "competition_year")) or fiscal_year
            installment = clean_text(columns.get(row, "installment"))
            # NSERC publishes annual expenditures.  The installment label is a
            # component of the same payment type, not a different amount type;
            # keep it in component_key so multiple installments are preserved
            # without breaking financial aggregation.
            repo.upsert_award(
                project_id=project_id,
                agency=AGENCY,
                agency_source_id=self.source_id,
                program=clean_text(columns.get(row, "program")),
                amount=parse_amount(columns.get(row, "amount")),
                currency="CAD",
                award_year=award_year,
                fiscal_year=fiscal_year,
                amount_type="expenditure",
                component_key=installment or None,
                grant_identifier=app_id,
                competition_identifier=str(award_year) if award_year else None,
                source_url=asset["url"],
                source_id=self.source_id,
                evidence_level="A",
                confidence=97.0,
            )

            institution_name = clean_text(columns.get(row, "institution"))
            province = clean_text(columns.get(row, "province_en"))
            institution_id = None
            if institution_name:
                institution_id = repo.get_or_create_institution(
                    institution_name, province=province, source_id=self.source_id)
                repo.link_project_institution(project_id, institution_id, "host",
                                              confidence=97.0, source_id=self.source_id)

            applicant = clean_text(columns.get(row, "applicant_name"))
            if applicant:
                researcher_id = repo.upsert_researcher(
                    applicant,
                    institution_id=institution_id,
                    department=clean_text(columns.get(row, "department")),
                    source_id=self.source_id,
                    verification_level="B",
                    confidence=85.0,
                )
                repo.link_researcher_project(
                    researcher_id, project_id, "Principal Investigator",
                    is_pi=True, confidence=95.0,
                    role_evidence="NSERC awards open data (Name-Nom column)",
                    source_id=self.source_id,
                )

            repo.add_evidence("project", project_id, source_id=self.source_id,
                              source_url=asset["url"], evidence_type="open_data_row",
                              raw_id=raw_id, confidence=97.0)
            kept += 1
            self.note_kept()
        return seen, kept

    # ------------------------------------------------------------------
    # Co-applicants
    # ------------------------------------------------------------------
    def _process_coapplicants(self, repo: Repository, asset: dict, path) -> tuple[int, int]:
        columns, rows = self._rows(path)
        if columns is None:
            return 0, 0
        if "coapp_name" not in columns:
            raise ValueError(f"Unrecognised co-applicant columns: {columns.describe()}")
        seen = kept = 0
        for row in rows:
            seen += 1
            self.note_seen()
            app_id = clean_text(columns.get(row, "application_id"))
            name = clean_text(columns.get(row, "coapp_name"))
            if not app_id or not name:
                continue
            project = repo.get_project_by_identity(f"nserc:{app_id}")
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
            raw_id = repo.save_raw(self.source_id, asset["url"], row,
                                   locator=app_id, evidence_type="open_data_row")
            researcher_id = repo.upsert_researcher(
                name, institution_id=institution_id, source_id=self.source_id,
                verification_level="B", confidence=82.0,
            )
            repo.link_researcher_project(
                researcher_id, project.project_id, "Co-applicant",
                is_co=True, confidence=90.0, source_id=self.source_id,
                role_evidence="NSERC co-applicants open data",
            )
            kept += 1
            self.note_kept()
        return seen, kept

    # ------------------------------------------------------------------
    # Partners
    # ------------------------------------------------------------------
    def _process_partners(self, repo: Repository, asset: dict, path) -> tuple[int, int]:
        columns, rows = self._rows(path)
        if columns is None:
            return 0, 0
        if "partner_institution" not in columns:
            raise ValueError(f"Unrecognised partner columns: {columns.describe()}")
        seen = kept = 0
        for row in rows:
            seen += 1
            self.note_seen()
            app_id = clean_text(columns.get(row, "application_id"))
            partner = clean_text(columns.get(row, "partner_institution"))
            if not app_id or not partner:
                continue
            project = repo.get_project_by_identity(f"nserc:{app_id}")
            if project is None:
                continue
            repo.save_raw(self.source_id, asset["url"], row, locator=app_id,
                          evidence_type="open_data_row")
            repo.add_partnership(
                partner, project.project_id,
                partner_type=clean_text(columns.get(row, "partner_type")),
                relationship_type="partner",
                contribution_status="not_disclosed",
                source_url=asset["url"],
                source_id=self.source_id,
                evidence_level="A",
            )
            kept += 1
            self.note_kept()
        return seen, kept

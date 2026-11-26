"""Fonds de recherche du Québec (FRQ) collector (Group B).

Three Données Québec CKAN datasets publish annual funding lists:

* FRQNT – Nature et technologies
* FRQS  – Santé
* FRQSC – Société et culture

Files cover fiscal 2018-19 onward. The published tables contain no project
title or abstract; only research domains, research objects, application fields
and keywords. Project labels are therefore explicitly derived (program +
research object) and flagged in the project notes rather than invented.
"""
from __future__ import annotations

import itertools
import logging
import re
from urllib.parse import urljoin

from bs4 import BeautifulSoup

from core.utils import clean_text, parse_amount, parse_date, stable_id
from database.repository import Repository
from processing.classification import get_classifier
from scrapers.base import BaseScraper
from scrapers.columns import ColumnMap
from scrapers.datasets import download_many

log = logging.getLogger("ccrf.frq")

DATASET_PAGES = {
    "FRQNT": ("https://www.donneesquebec.ca/recherche/dataset/"
              "liste-du-financement-accorde-par-le-fonds-de-recherche-du-quebec-nature-et-technologies"),
    "FRQS": ("https://www.donneesquebec.ca/recherche/dataset/"
             "liste-du-financement-accorde-par-le-fonds-de-recherche-du-quebec-sante"),
    "FRQSC": ("https://www.donneesquebec.ca/recherche/dataset/"
              "liste-du-financement-accorde-par-le-fonds-de-recherche-du-quebec-societe-et-culture"),
}
AGENCY = "Fonds de recherche du Québec"
_YEAR_RE = re.compile(r"(20\d{2})[-_](20\d{2}|\d{2})")


def _period_end_year(value) -> int | None:
    text = clean_text(value)
    if not text:
        return None
    years = re.findall(r"20\d{2}", text)
    if years:
        return int(years[-1])
    return None


def _period_start_year(value) -> int | None:
    text = clean_text(value)
    if not text:
        return None
    years = re.findall(r"20\d{2}", text)
    return int(years[0]) if years else None


class FRQScraper(BaseScraper):
    source_id = "frq"

    # ------------------------------------------------------------------
    def collect(self, repo: Repository) -> None:
        assets: list[dict] = []
        for fund in DATASET_PAGES:
            assets.extend(self._inventory(fund))
        if not assets:
            raise RuntimeError("No FRQ funding CSV resources found")

        years = sorted({a["year"] for a in assets})
        wanted = set(self.year_filter(years))
        assets = [a for a in assets if a["year"] in wanted]
        self.stats["message"] = str({"years": [min(years), max(years)],
                                      "selected": sorted(wanted), "resources": len(assets)})
        log.info("FRQ inventory: %s-%s (%d files)", min(years), max(years), len(assets))

        results = {r["url"]: r for r in download_many(
            self.http,
            [(a["url"], self.asset_path(f"{a['fund']}_{a['year']}_{a['filename']}")) for a in assets],
            workers=int(self.options.get("workers") or 6),
            force=bool(self.options.get("refresh")), min_bytes=100,
        )}

        for asset in assets:
            result = results.get(asset["url"], {})
            if not result.get("ok"):
                self.note_failed()
                log.warning("FRQ %s download failed: %s", asset["name"], result.get("error"))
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
                log.exception("FRQ %s failed: %s", asset["name"], exc)
                repo.mark_asset(self.source_id, asset["key"], status="failed",
                                content_hash=result.get("sha256"), message=str(exc))
                repo.s.commit()

    # ------------------------------------------------------------------
    def _inventory(self, fund: str) -> list[dict]:
        """Read resource links from the public dataset page.

        Données Québec disallows its CKAN ``/api/`` paths in robots.txt, so the
        human-readable dataset page is used to discover the CSV resources
        instead. Resource download URLs carry no query string and are allowed.
        """
        page_url = DATASET_PAGES[fund]
        html = self.http.get_text(page_url)
        soup = BeautifulSoup(html, "lxml")
        out: dict[str, dict] = {}
        for anchor in soup.find_all(attrs={"data-lien": True}):
            description = str(anchor.get("data-desc") or "")
            if "CSV" not in description.upper():
                continue
            url = str(anchor["data-lien"]).strip()
            if not url.lower().endswith(".csv"):
                url += ".csv"
            url = urljoin(page_url, url)
            filename = url.rsplit("/", 1)[-1]
            match = _YEAR_RE.search(filename) or _YEAR_RE.search(description)
            if not match:
                continue
            year = int(match.group(1))
            if url in out:
                continue
            out[url] = {
                "fund": fund, "year": year, "name": filename, "url": url,
                "filename": re.sub(r"[^A-Za-z0-9._-]+", "_", filename),
                "key": f"{fund}_{year}_{filename}",
            }
        return sorted(out.values(), key=lambda a: (a["fund"], a["year"]))

    # ------------------------------------------------------------------
    def _process_asset(self, repo: Repository, asset: dict, result: dict) -> None:
        digest = result.get("sha256")
        if repo.asset_processed(self.source_id, asset["key"], digest):
            log.info("FRQ %s already processed", asset["key"])
            return
        stream = self.stream_rows(result["path"])
        try:
            first = next(stream)
        except StopIteration:
            return
        columns = ColumnMap(first.keys())
        rows = itertools.chain([first], stream)
        if "record_key" not in columns:
            raise ValueError(f"Unrecognised FRQ columns: {columns.describe()}")

        classifier = get_classifier()
        seen = kept = 0
        for row in rows:
            seen += 1
            self.note_seen()
            dossier = clean_text(columns.get(row, "record_key"))
            domains = clean_text(columns.get(row, "research_domains"))
            object1 = clean_text(columns.get(row, "research_object_1"))
            object2 = clean_text(columns.get(row, "research_object_2"))
            field1 = clean_text(columns.get(row, "application_field_1"))
            field2 = clean_text(columns.get(row, "application_field_2"))
            keywords = clean_text(columns.get(row, "keywords"))
            program = clean_text(columns.get(row, "program"))
            stream_name = clean_text(columns.get(row, "program_stream"))
            haystack = " ".join(p for p in (domains, object1, object2, field1, field2,
                                            keywords, program, stream_name) if p)
            if not haystack or not classifier.may_match_any(haystack):
                continue
            classification = classifier.classify(
                title=object1 or program,
                keywords=keywords,
                extra=" ".join(p for p in (domains, object2, field1, field2, stream_name) if p),
            )
            if not classification.is_relevant:
                continue

            if not dossier:
                dossier = stable_id("frqdossier", asset["fund"],
                                    columns.get(row, "applicant_name"),
                                    columns.get(row, "fiscal_year"), program, object1)
            identity = f"frq:{asset['fund']}:{dossier}"
            payload = dict(zip(first.keys(), row))
            raw_id = repo.save_raw(self.source_id, asset["url"], payload, locator=dossier)

            descriptor = object1 or field1 or domains
            label = program or f"Dossier {dossier}"
            if descriptor and descriptor.upper() not in {"S.O.", "N/A"}:
                label = f"{label} — {descriptor}"
            fiscal_year = _period_end_year(columns.get(row, "fiscal_year"))
            start_year = _period_start_year(columns.get(row, "start_period"))
            project_id = repo.upsert_project(
                identity, label, title_original=label, title_fr=label,
                main_research_area=object1 or domains,
                start_date=parse_date(columns.get(row, "start_period")),
                status="awarded", source_id=self.source_id,
                verification_level="A", confidence=94.0, raw_id=raw_id,
                notes="FRQ does not publish project titles; label derived from program and research object fields.",
            )
            repo.upsert_classification(project_id, classification)

            amount_total = parse_amount(columns.get(row, "amount_total"))
            amount_research = parse_amount(columns.get(row, "amount_research"))
            if amount_total is not None:
                repo.upsert_award(
                    project_id=project_id, agency=AGENCY, agency_source_id=self.source_id,
                    program=stream_name or program, amount=amount_total, currency="CAD",
                    award_year=start_year, fiscal_year=fiscal_year, amount_type="total",
                    grant_identifier=dossier, source_url=asset["url"],
                    source_id=self.source_id, evidence_level="A", confidence=94.0,
                    component_key=f"{fiscal_year}:total",
                )
            if amount_research is not None and amount_research != amount_total:
                repo.upsert_award(
                    project_id=project_id, agency=AGENCY, agency_source_id=self.source_id,
                    program=stream_name or program, amount=amount_research, currency="CAD",
                    award_year=start_year, fiscal_year=fiscal_year,
                    amount_type="research_amount", grant_identifier=dossier,
                    source_url=asset["url"], source_id=self.source_id,
                    evidence_level="A", confidence=94.0,
                    component_key=f"{fiscal_year}:research",
                )

            institution_name = clean_text(columns.get(row, "institution"))
            institution_id = None
            if institution_name:
                institution_id = repo.get_or_create_institution(
                    institution_name,
                    province=clean_text(columns.get(row, "province_fr")),
                    source_id=self.source_id,
                    country=clean_text(columns.get(row, "country_fr")),
                )
                repo.link_project_institution(project_id, institution_id, "host",
                                              confidence=94.0, source_id=self.source_id)
            holder = clean_text(columns.get(row, "applicant_name"))
            if holder:
                researcher_id = repo.upsert_researcher(
                    holder, institution_id=institution_id, source_id=self.source_id,
                    verification_level="B", confidence=85.0,
                )
                repo.link_researcher_project(
                    researcher_id, project_id, "Principal Investigator", is_pi=True,
                    confidence=92.0, source_id=self.source_id,
                    role_evidence=f"FRQ {asset['fund']} Titulaire",
                )
            repo.add_evidence("project", project_id, source_id=self.source_id,
                              source_url=asset["url"], evidence_type="open_data_row",
                              raw_id=raw_id, confidence=94.0)
            kept += 1
            self.note_kept()
        self.note_asset()
        repo.mark_asset(self.source_id, asset["key"], status="done", content_hash=digest,
                        seen=seen, kept=kept)
        log.info("FRQ %s: %d rows, %d kept", asset["key"], seen, kept)

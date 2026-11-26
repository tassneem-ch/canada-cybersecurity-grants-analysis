"""CIHR grants and awards collector (Group A).

Source: CIHR Grants and Awards open data (CKAN
``49edb1d7-5cb4-4fa7-897c-515d1aad5da3``). One Excel workbook per fiscal year
from 2000-01 onward, each with five sheets:

* ``G&A_S&B`` – one row per funded grant (title, abstract, keywords, amounts)
* ``Research_Team_Equipe_Recherche`` – nominated/co-investigators and roles
* ``Research_Categories_Recherche`` – research classification terms
* ``Partners_Partenaires`` – partner organisations
* ``Institutions_Etablissements`` – institution reference table

Workbooks are streamed with openpyxl ``read_only`` to keep memory bounded.
Only cybersecurity-relevant grants are persisted; every workbook is retained.
"""
from __future__ import annotations

import logging
import re
from datetime import date
from typing import Any

import openpyxl

from core.utils import clean_text, guess_language, parse_amount, parse_date, stable_id
from database.repository import Repository
from processing.classification import get_classifier
from scrapers.base import BaseScraper
from scrapers.datasets import ckan_package, download_many

log = logging.getLogger("ccrf.cihr")

DATASET_ID = "49edb1d7-5cb4-4fa7-897c-515d1aad5da3"
AGENCY = "Canadian Institutes of Health Research"
AGENCY_SHORT = "CIHR"
_YEAR_RE = re.compile(r"CIHR Investments\s+(\d{4})-(\d{2})", re.IGNORECASE)

COLUMNS = {
    "funding_code": "FundingCode_CodeFinancement",
    "fiscal_year": "FiscalYear_AnneeFinanciere",
    "ref": "FundingReferenceNumber_NumeroReferenceFinancement",
    "family_name": "FamilyName_NomFamille",
    "first_name": "FirstName_Prenom",
    "middle_name": "MiddleName_DeuxiemePrenom",
    "institution_paid_en": "InstitutionPaidNameEN_NomEtablissementPayeAN",
    "institution_code": "ResearchInstitutionCode_CodeEtablissementRecherche",
    "institution_research_en": "ResearchInstitutionNameEN_NomEtablissementRechercheAN",
    "department": "ResearchInstitutionDepartment_DepartementEtablissementRecherche",
    "competition_code": "CompetitionCode_CodeConcours",
    "program": "ProgramNameEN_NomProgrammeAN",
    "program_type": "ProgramTypeEN_TypeProgrammeAN",
    "committee": "CommitteeNameEN_NomComiteAN",
    "competition_date": "CompetitionDate_DateConcours",
    "competition_fy": "CompetitionFY_AFConcours",
    "start_date": "FundingStartDate_DatePremierVersement",
    "end_date": "FundingEndDate_DateDernierVersement",
    "amount_paid": "AmountPaidFY_MontantPayeAF",
    "total_paid": "TotalAmountPaid_MontantTotalPaye",
    "total_awarded": "TotalAmountAwarded_MontantTotalAccorde",
    "theme": "PrimaryThemeEN_ThemePrincipalAN",
    "institute": "PrimaryInstituteEN_InstitutPrincipalAN",
    "categories": "AllResearchCategoriesEN_TousCategoriesRechercheAN",
    "title": "ApplicationTitle_TitreDemande",
    "abstract": "ApplicationAbstract_ResumeDemande",
    "keywords": "ApplicationKeywords_MotsClesDemande",
}

TEAM_COLUMNS = {
    "ref": "FundingReferenceNumber_NumeroReferenceFinancement",
    "family_name": "FamilyName_NomFamille",
    "first_name": "FirstName_Prenom",
    "middle_name": "MiddleName_DeuxiemePrenom",
    "role": "RoleEN_RoleAN",
    "institution": "AffiliatedInstitutionNameEN_NomEtablissementAffiliationAN",
    "institution_code": "AffiliatedInstitutionCode_CodeEtablissementAffiliation",
}

PARTNER_COLUMNS = {
    "ref": "FundingReferenceNumber_NumeroReferenceFinancement",
    "partner": "PartnerInstitutionNameEN_NomEtablissementPartenaireAN",
    "partner_code": "PartnerInstitutionCode_CodeEtablissementPartenaire",
}

INSTITUTION_COLUMNS = {
    "code": "InstitutionCode_CodeEtablissement",
    "name": "InstitutionNameEN_NomEtablissementAN",
    "type": "InstitutionTypeEN_TypeEtablissementAN",
    "city": "InstitutionCity_VilleEtablissement",
    "province": "InstitutionProvinceEN_ProvinceEtablissementAN",
    "country": "InstitutionCountryEN_PaysEtablissementAN",
}


def _fiscal_end_year(value: Any) -> int | None:
    text = re.sub(r"\D", "", str(value or ""))
    if len(text) == 6:  # 202122 -> 2022
        return 2000 + int(text[4:6])
    if len(text) == 4:
        return int(text)
    return None


def _competition_start_year(value: Any) -> int | None:
    text = re.sub(r"\D", "", str(value or ""))
    if len(text) >= 4:
        return int(text[:4])
    return None


class CIHRScraper(BaseScraper):
    source_id = "cihr"

    # ------------------------------------------------------------------
    def collect(self, repo: Repository) -> None:
        package = ckan_package(self.http, DATASET_ID)
        assets = self._inventory(package)
        if not assets:
            raise RuntimeError("CIHR CKAN package contained no annual workbooks")
        years = [a["start_year"] for a in assets]
        wanted = set(self.year_filter(sorted(set(years))))
        assets = [a for a in assets if a["start_year"] in wanted]
        self.stats["message"] = str({"years": [min(years), max(years)],
                                      "selected": sorted(wanted), "resources": len(assets)})
        log.info("CIHR inventory: %s-%s (%d workbooks)", min(years), max(years), len(assets))

        results = {r["url"]: r for r in download_many(
            self.http,
            [(a["url"], self.asset_path(f"FY{a['start_year']}_{a['filename']}")) for a in assets],
            workers=int(self.options.get("workers") or 6),
            force=bool(self.options.get("refresh")), min_bytes=10_000,
        )}

        for asset in assets:
            result = results.get(asset["url"], {})
            if not result.get("ok"):
                self.note_failed()
                log.warning("CIHR %s download failed: %s", asset["name"], result.get("error"))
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
                log.exception("CIHR %s failed: %s", asset["name"], exc)
                repo.mark_asset(self.source_id, asset["key"], status="failed",
                                content_hash=result.get("sha256"), message=str(exc))
                repo.s.commit()

    # ------------------------------------------------------------------
    def _inventory(self, package: dict) -> list[dict]:
        found: dict[int, dict] = {}
        for resource in package.get("resources", []):
            name = (resource.get("name") or "").strip()
            url = resource.get("url") or ""
            if "archive" in name.lower() or "metadata" in name.lower():
                continue
            match = _YEAR_RE.search(name)
            if not match or not url.lower().endswith(".xlsx"):
                continue
            start_year = int(match.group(1))
            if start_year in found:
                continue
            filename = re.sub(r"[^A-Za-z0-9._-]+", "_", url.rsplit("/", 1)[-1])
            found[start_year] = {
                "start_year": start_year, "name": name, "url": url, "filename": filename,
                "key": f"FY{start_year}_{filename}",
            }
        return sorted(found.values(), key=lambda a: a["start_year"])

    # ------------------------------------------------------------------
    def _process_asset(self, repo: Repository, asset: dict, result: dict) -> None:
        digest = result.get("sha256")
        if repo.asset_processed(self.source_id, asset["key"], digest):
            log.info("CIHR %s already processed", asset["name"])
            return
        wb = openpyxl.load_workbook(result["path"], read_only=True, data_only=True)
        try:
            institutions = self._institution_lookup(wb)
            seen, kept = self._process_main(repo, asset, wb, institutions)
            t_seen, t_kept = self._process_team(repo, asset, wb, institutions)
            p_seen, p_kept = self._process_partners(repo, asset, wb)
        finally:
            wb.close()
        totals = (seen + t_seen + p_seen, kept + t_kept + p_kept)
        self.note_asset()
        repo.mark_asset(self.source_id, asset["key"], status="done", content_hash=digest,
                        seen=totals[0], kept=totals[1])
        log.info("CIHR %s: %d rows, %d kept", asset["name"], totals[0], totals[1])

    # ------------------------------------------------------------------
    def _institution_lookup(self, wb) -> dict[str, dict]:
        if "Institutions_Etablissements" not in wb.sheetnames:
            return {}
        ws = wb["Institutions_Etablissements"]
        rows = ws.iter_rows(values_only=True)
        try:
            header = list(next(rows))
        except StopIteration:
            return {}
        idx = {name: i for i, name in enumerate(header)}
        out: dict[str, dict] = {}
        for row in rows:
            code = self._cell(row, idx, INSTITUTION_COLUMNS["code"])
            if not code:
                continue
            out[str(code)] = {
                "name": self._cell(row, idx, INSTITUTION_COLUMNS["name"]),
                "type": self._cell(row, idx, INSTITUTION_COLUMNS["type"]),
                "city": self._cell(row, idx, INSTITUTION_COLUMNS["city"]),
                "province": self._cell(row, idx, INSTITUTION_COLUMNS["province"]),
                "country": self._cell(row, idx, INSTITUTION_COLUMNS["country"]),
            }
        return out

    @staticmethod
    def _cell(row, idx: dict[str, int], column: str):
        pos = idx.get(column)
        if pos is None or pos >= len(row):
            return None
        value = row[pos]
        return None if value is None else value

    def _ensure_institution(self, repo: Repository, name: Any, code: Any,
                            institutions: dict[str, dict]) -> str | None:
        clean_name = clean_text(name)
        meta = institutions.get(str(code)) if code else None
        if not clean_name and meta:
            clean_name = clean_text(meta.get("name"))
        if not clean_name:
            return None
        inst_type = clean_text((meta or {}).get("type")) or "university"
        return repo.get_or_create_institution(
            clean_name,
            province=clean_text((meta or {}).get("province")),
            city=clean_text((meta or {}).get("city")),
            institution_type=inst_type,
            source_id=self.source_id,
            country=clean_text((meta or {}).get("country")),
        )

    # ------------------------------------------------------------------
    def _process_main(self, repo: Repository, asset: dict, wb, institutions: dict) -> tuple[int, int]:
        if "G&A_S&B" not in wb.sheetnames:
            raise ValueError("CIHR workbook missing G&A_S&B sheet")
        ws = wb["G&A_S&B"]
        rows = ws.iter_rows(values_only=True)
        try:
            header = list(next(rows))
        except StopIteration:
            return 0, 0
        idx = {name: i for i, name in enumerate(header)}
        classifier = get_classifier()
        seen = kept = 0
        for row in rows:
            seen += 1
            self.note_seen()
            title = clean_text(self._cell(row, idx, COLUMNS["title"]))
            abstract = clean_text(self._cell(row, idx, COLUMNS["abstract"]))
            keywords = clean_text(self._cell(row, idx, COLUMNS["keywords"]))
            if not title:
                continue
            theme = clean_text(self._cell(row, idx, COLUMNS["theme"]))
            institute = clean_text(self._cell(row, idx, COLUMNS["institute"]))
            categories = clean_text(self._cell(row, idx, COLUMNS["categories"]))
            program = clean_text(self._cell(row, idx, COLUMNS["program"]))
            extra = " ".join(p for p in (theme, institute, categories, program) if p)

            haystack = " ".join(p for p in (title, abstract, keywords, extra) if p)
            if not classifier.may_match_any(haystack):
                continue
            result = classifier.classify(title, abstract, keywords, extra=extra)
            if not result.is_relevant:
                continue

            ref = clean_text(self._cell(row, idx, COLUMNS["ref"]))
            if not ref:
                continue
            funding_code = clean_text(self._cell(row, idx, COLUMNS["funding_code"])) or ""
            payload = dict(zip(header, row))
            raw_id = repo.save_raw(self.source_id, asset["url"], payload, locator=ref)

            lang = guess_language(title)
            project_id = repo.upsert_project(
                f"cihr:{ref}", title, title_original=title,
                title_en=title if lang == "en" else None,
                title_fr=title if lang == "fr" else None,
                abstract=abstract, main_research_area=theme or institute,
                start_date=parse_date(self._cell(row, idx, COLUMNS["start_date"])),
                end_date=parse_date(self._cell(row, idx, COLUMNS["end_date"])),
                status="awarded", source_id=self.source_id,
                verification_level="A", confidence=97.0, raw_id=raw_id,
            )
            repo.upsert_classification(project_id, result)

            fiscal_year = _fiscal_end_year(self._cell(row, idx, COLUMNS["fiscal_year"]))
            competition_year = (_competition_start_year(self._cell(row, idx, COLUMNS["competition_fy"]))
                                or _competition_start_year(self._cell(row, idx, COLUMNS["competition_date"])))
            amount_paid = parse_amount(self._cell(row, idx, COLUMNS["amount_paid"]))
            if amount_paid is not None:
                repo.upsert_award(
                    project_id=project_id, agency=AGENCY, agency_source_id=self.source_id,
                    program=program, amount=amount_paid, currency="CAD",
                    award_year=competition_year, fiscal_year=fiscal_year,
                    amount_type="paid_fiscal_year", grant_identifier=ref,
                    competition_identifier=clean_text(self._cell(row, idx, COLUMNS["competition_code"])),
                    source_url=asset["url"], source_id=self.source_id,
                    evidence_level="A", confidence=97.0,
                    component_key=f"{funding_code}:{fiscal_year}:{amount_paid}",
                )
            total_awarded = parse_amount(self._cell(row, idx, COLUMNS["total_awarded"]))
            if total_awarded is not None and total_awarded > 0:
                repo.upsert_award(
                    project_id=project_id, agency=AGENCY, agency_source_id=self.source_id,
                    program=program, amount=total_awarded, currency="CAD",
                    award_year=competition_year, fiscal_year=competition_year or fiscal_year,
                    amount_type="total_awarded", grant_identifier=ref,
                    competition_identifier=clean_text(self._cell(row, idx, COLUMNS["competition_code"])),
                    source_url=asset["url"], source_id=self.source_id,
                    evidence_level="A", confidence=97.0,
                    award_key=f"cihr:total:{ref}:{funding_code}:{program or ''}",
                    update_amount=True,
                )

            research_institution = self._cell(row, idx, COLUMNS["institution_research_en"])
            institution_name = (clean_text(research_institution)
                                or clean_text(self._cell(row, idx, COLUMNS["institution_paid_en"])))
            institution_id = self._ensure_institution(
                repo, institution_name, self._cell(row, idx, COLUMNS["institution_code"]), institutions)
            if institution_id:
                repo.link_project_institution(project_id, institution_id, "host",
                                              confidence=97.0, source_id=self.source_id)

            family = clean_text(self._cell(row, idx, COLUMNS["family_name"]))
            first = clean_text(self._cell(row, idx, COLUMNS["first_name"]))
            middle = clean_text(self._cell(row, idx, COLUMNS["middle_name"]))
            if family:
                full_name = " ".join(p for p in (first, middle, family) if p)
                researcher_id = repo.upsert_researcher(
                    full_name, first_name=first, last_name=family,
                    institution_id=institution_id,
                    department=clean_text(self._cell(row, idx, COLUMNS["department"])),
                    source_id=self.source_id, verification_level="A", confidence=94.0,
                )
                repo.link_researcher_project(
                    researcher_id, project_id, "Principal Investigator",
                    is_pi=True, confidence=96.0, source_id=self.source_id,
                    role_evidence="CIHR G&A_S&B applicant",
                )

            repo.add_evidence("project", project_id, source_id=self.source_id,
                              source_url=asset["url"], evidence_type="open_data_row",
                              raw_id=raw_id, confidence=97.0)
            kept += 1
            self.note_kept()
        return seen, kept

    # ------------------------------------------------------------------
    def _process_team(self, repo: Repository, asset: dict, wb, institutions: dict) -> tuple[int, int]:
        if "Research_Team_Equipe_Recherche" not in wb.sheetnames:
            return 0, 0
        ws = wb["Research_Team_Equipe_Recherche"]
        rows = ws.iter_rows(values_only=True)
        try:
            header = list(next(rows))
        except StopIteration:
            return 0, 0
        idx = {name: i for i, name in enumerate(header)}
        existing = self._existing_project_ids(repo)
        seen = kept = 0
        for row in rows:
            seen += 1
            self.note_seen()
            ref = clean_text(self._cell(row, idx, TEAM_COLUMNS["ref"]))
            if not ref or stable_id("prj", f"cihr:{ref}") not in existing:
                continue
            family = clean_text(self._cell(row, idx, TEAM_COLUMNS["family_name"]))
            if not family:
                continue
            first = clean_text(self._cell(row, idx, TEAM_COLUMNS["first_name"]))
            middle = clean_text(self._cell(row, idx, TEAM_COLUMNS["middle_name"]))
            role = clean_text(self._cell(row, idx, TEAM_COLUMNS["role"])) or "Co-Investigator"
            institution_id = self._ensure_institution(
                repo, self._cell(row, idx, TEAM_COLUMNS["institution"]),
                self._cell(row, idx, TEAM_COLUMNS["institution_code"]), institutions)
            payload = dict(zip(header, row))
            repo.save_raw(self.source_id, asset["url"], payload, locator=ref)
            researcher_id = repo.upsert_researcher(
                " ".join(p for p in (first, middle, family) if p),
                first_name=first, last_name=family, institution_id=institution_id,
                source_id=self.source_id, verification_level="B", confidence=86.0,
            )
            is_co = "co" in role.lower()
            repo.link_researcher_project(
                researcher_id, stable_id("prj", f"cihr:{ref}"), role,
                is_pi=(not is_co and "principal" in role.lower()), is_co=is_co,
                confidence=90.0, source_id=self.source_id,
                role_evidence="CIHR Research_Team sheet",
            )
            kept += 1
            self.note_kept()
        return seen, kept

    # ------------------------------------------------------------------
    def _process_partners(self, repo: Repository, asset: dict, wb) -> tuple[int, int]:
        if "Partners_Partenaires" not in wb.sheetnames:
            return 0, 0
        ws = wb["Partners_Partenaires"]
        rows = ws.iter_rows(values_only=True)
        try:
            header = list(next(rows))
        except StopIteration:
            return 0, 0
        idx = {name: i for i, name in enumerate(header)}
        existing = self._existing_project_ids(repo)
        seen = kept = 0
        for row in rows:
            seen += 1
            self.note_seen()
            ref = clean_text(self._cell(row, idx, PARTNER_COLUMNS["ref"]))
            partner = clean_text(self._cell(row, idx, PARTNER_COLUMNS["partner"]))
            if not ref or not partner or stable_id("prj", f"cihr:{ref}") not in existing:
                continue
            payload = dict(zip(header, row))
            repo.save_raw(self.source_id, asset["url"], payload, locator=ref)
            repo.add_partnership(
                partner, stable_id("prj", f"cihr:{ref}"),
                partner_type="partner", relationship_type="partner",
                contribution_status="not_disclosed", source_url=asset["url"],
                source_id=self.source_id, evidence_level="A",
            )
            kept += 1
            self.note_kept()
        return seen, kept

    def _existing_project_ids(self, repo: Repository) -> set[str]:
        from sqlalchemy import select

        from database.models import Project
        return set(repo.s.execute(
            select(Project.project_id).where(Project.source_id == self.source_id)
        ).scalars())

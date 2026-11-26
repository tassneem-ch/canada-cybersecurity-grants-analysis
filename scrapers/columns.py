"""Resolve source-specific column names to stable semantic fields.

Government open-data files rename columns between years (accents, hyphens,
typos such as ``ProgramNaneEN``). Collectors resolve columns once per file
so the parsing logic stays stable across the full historical series.
"""
from __future__ import annotations

import re
from typing import Any, Iterable

from core.utils import normalize_text

# Semantic field -> ordered candidate header names.
FIELD_ALIASES: dict[str, tuple[str, ...]] = {
    # common
    "application_id": ("ApplicationID", "Application ID"),
    "file_number": ("File_Number", "File Number"),
    "record_key": ("cle", "Dossier"),
    "role": ("Role-Rôle", "Role"),
    "fiscal_year": ("FiscalYear-Exercice financier", "Fiscal Year", "Annee_financiere",
                    "Annee_financire"),
    "competition_year": ("CompetitionYear-Année de concours", "Competition Year"),
    "amount": ("AwardAmount", "Award Amount", "Amount-Montant", "Amount"),
    "title": ("ApplicationTitle", "ProjectTitle", "Title-Titre", "Title"),
    "summary": ("ApplicationSummary", "Summary", "Abstract"),
    "keywords": ("ApplicationKeywords", "Keywords-Mots-clés", "Keyword", "Keywords",
                 "Mots_cles", "Mots-clés", "Mots clés"),
    "program": ("ProgramNameEN", "ProgramNaneEN", "Program Name EN", "Program", "Programme"),
    "group": ("GroupEN", "Group"),
    "committee": ("CommitteeNameEN", "Committee"),
    "area": ("AreaOfApplicationEN", "Area of Application"),
    "subject": ("ResearchSubjectEN", "Research Subject"),
    "discipline": ("SSHRC_Discipline_EN", "DisciplineEN", "Discipline"),
    "main_discipline": ("SSHRC_Main_Discipline", "MainDisciplineEN", "Main Discipline"),
    "area_of_research": ("SSHRC_Area_of_Research", "Area_of_ResearchEN", "Area of Research"),
    "installment": ("installment", "Installment"),
    # applicant / institution
    "applicant_name": ("Name-Nom", "Titulaire", "Applicant Name"),
    "department": ("Department-Département", "Department"),
    "organization_id": ("OrganizationID", "Organization ID"),
    "institution": ("Institution-Établissement", "Institution", "etablissement"),
    "institution_fr": ("Établissement", "Etablissement"),
    "province_en": ("ProvinceEN", "Province", "Province_etablissement"),
    "country_en": ("CountryEN", "Country"),
    # co-applicants
    "coapp_name": ("CoApplicantName-NomCoApplicant", "Co-Applicant Name"),
    "coapp_org_id": ("CoAppOrganizationID", "Co-Applicant Organization ID"),
    "coapp_institution": ("CoAppInstitution-Établissement", "Co-Applicant Institution"),
    # partners
    "partner_org_id": ("PartOrganizationID", "Partner Organization ID"),
    "partner_institution": ("PartInstitution-Établissement", "Partner Institution"),
    "partner_type": ("OrgType", "Org_Type_EN", "Organization Type", "Type_EN"),
    "partner_type_fr": ("OrgTypeFR", "Org_Type_FR"),
    # FRQ (Données Québec, French headers)
    "fund": ("Fonds",),
    "cofunding": ("Cofinancement",),
    "start_period": ("Debut_Financement", "Debut_financemnet"),
    "recipient_type": ("Type_de_Recipiendaire",),
    "research_domains": ("Domaines_de_recherche",),
    "research_object_1": ("Objet_de_recherche_1", "Objet_de_recherche 1"),
    "research_object_2": ("Objet_de_recherche_2", "Objet_de_recherche 2"),
    "application_field_1": ("Champs_d_application_1", "Champs_d_application 1"),
    "application_field_2": ("Champs_d_application_2", "Champs_d_application 2"),
    "program_stream": ("Programme_-_volet", "Programme_volet", "Programme - volet"),
    "amount_research": ("Montant_recherche",),
    "amount_indirect": ("Frais_indirect", "Frais_indirects"),
    "amount_total": ("Montant_total",),
    "country_fr": ("Pays_etablissement",),
    "province_fr": ("Province_etablissement",),
}

_NON_ALNUM = re.compile(r"[^a-z0-9]+")


def column_key(name: str) -> str:
    """Normalise a header: accents, punctuation and case removed."""
    return _NON_ALNUM.sub("", normalize_text(name))


class ColumnMap:
    """Maps semantic fields to the actual keys present in a CSV row."""

    def __init__(self, headers: Iterable[str]):
        normed = {h: column_key(h) for h in headers}
        self.headers = list(headers)
        self.map: dict[str, str] = {}
        for field, aliases in FIELD_ALIASES.items():
            matched = self._resolve(normed, aliases)
            if matched:
                self.map[field] = matched

    @staticmethod
    def _resolve(normed: dict[str, str], aliases: tuple[str, ...]) -> str | None:
        alias_keys = [column_key(a) for a in aliases]
        for alias in alias_keys:
            for header, key in normed.items():
                if key == alias:
                    return header
        # tolerant prefix match (handles suffixes such as "EN"/"FR" or typos)
        for alias in alias_keys:
            if len(alias) < 6:
                continue
            for header, key in normed.items():
                if key.startswith(alias):
                    return header
        return None

    def __contains__(self, field: str) -> bool:
        return field in self.map

    def get(self, row: dict[str, Any], field: str, default: Any = None) -> Any:
        key = self.map.get(field)
        if key is None:
            return default
        value = row.get(key, default)
        return default if value == "" else value

    def raw_key(self, field: str) -> str | None:
        return self.map.get(field)

    def describe(self) -> dict[str, str]:
        return dict(self.map)

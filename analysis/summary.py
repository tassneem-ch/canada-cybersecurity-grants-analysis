"""Aggregations used by the Excel export, reports and CLI validation."""
from __future__ import annotations

from collections import defaultdict
from decimal import Decimal

import pandas as pd
from sqlalchemy import func, select

from database.models import (
    Award,
    Institution,
    Partnership,
    Project,
    ProjectClassification,
    ProjectInstitution,
    Researcher,
    ResearcherProject,
    Source,
)
from database.repository import Repository

TOTAL_TYPES = {"total", "total_awarded", "committed", "agreement_value"}
PAYMENT_TYPES = {"payment", "paid_fiscal_year", "research_amount", "expenditure"}


def _amount(award: Award) -> float:
    value = award.amount_cad if award.amount_cad is not None else award.amount
    return float(value) if value is not None else 0.0


def preferred_awards(repo: Repository) -> list[Award]:
    """Return one consistent set of award rows for summation.

    Some funders publish both annual payments and a total award value. Summing
    both double counts, so totals win when present; otherwise annual payments
    are used. Records without an amount are kept out of financial totals.
    """
    awards = list(repo.s.execute(select(Award)).scalars())
    projects_with_total = {a.project_id for a in awards
                           if a.project_id and (a.amount_type or "") in TOTAL_TYPES}
    out: list[Award] = []
    for award in awards:
        if award.amount is None and award.amount_cad is None:
            continue
        kind = (award.amount_type or "").lower()
        if kind in TOTAL_TYPES:
            out.append(award)
        elif kind in PAYMENT_TYPES and award.project_id not in projects_with_total:
            out.append(award)
        elif not kind:
            out.append(award)
    return out


class Analyzer:
    def __init__(self, repo: Repository):
        self.repo = repo
        self.s = repo.s
        self._awards = preferred_awards(repo)

    # ------------------------------------------------------------------
    def funding_by_agency_year(self) -> pd.DataFrame:
        rows: dict[tuple[str, int | None], dict] = defaultdict(
            lambda: {"amount": 0.0, "awards": 0, "projects": set()})
        for award in self._awards:
            key = (award.agency, award.fiscal_year or award.award_year)
            bucket = rows[key]
            bucket["amount"] += _amount(award)
            bucket["awards"] += 1
            if award.project_id:
                bucket["projects"].add(award.project_id)
        data = [{"Agency": agency, "Fiscal_Year": year, "Amount_CAD": round(bucket["amount"], 2),
                 "Award_Records": bucket["awards"], "Projects": len(bucket["projects"])}
                for (agency, year), bucket in rows.items()]
        return pd.DataFrame(data).sort_values(["Agency", "Fiscal_Year"], na_position="last") \
            if data else pd.DataFrame(columns=["Agency", "Fiscal_Year", "Amount_CAD",
                                               "Award_Records", "Projects"])

    # ------------------------------------------------------------------
    def funding_by_category(self) -> pd.DataFrame:
        categories = dict(self.s.execute(
            select(ProjectClassification.project_id, ProjectClassification.main_category)).all())
        rows: dict[tuple[str, str], dict] = defaultdict(
            lambda: {"amount": 0.0, "awards": 0, "projects": set()})
        for award in self._awards:
            category = categories.get(award.project_id) or "unclassified"
            key = (category, award.agency)
            bucket = rows[key]
            bucket["amount"] += _amount(award)
            bucket["awards"] += 1
            if award.project_id:
                bucket["projects"].add(award.project_id)
        data = [{"Category": category, "Agency": agency, "Amount_CAD": round(bucket["amount"], 2),
                 "Award_Records": bucket["awards"], "Projects": len(bucket["projects"])}
                for (category, agency), bucket in rows.items()]
        return pd.DataFrame(data).sort_values("Amount_CAD", ascending=False) if data else pd.DataFrame()

    # ------------------------------------------------------------------
    def funding_by_institution(self) -> pd.DataFrame:
        links = self.s.execute(
            select(ProjectInstitution.project_id, ProjectInstitution.institution_id)).all()
        project_institutions: dict[str, set[str]] = defaultdict(set)
        for project_id, institution_id in links:
            project_institutions[project_id].add(institution_id)
        rows: dict[str, dict] = defaultdict(lambda: {"amount": 0.0, "awards": 0, "projects": set()})
        for award in self._awards:
            for institution_id in project_institutions.get(award.project_id or "", set()):
                bucket = rows[institution_id]
                bucket["amount"] += _amount(award) / max(1, len(project_institutions[award.project_id]))
                bucket["awards"] += 1
                bucket["projects"].add(award.project_id)
        institutions = {i.institution_id: i for i in self.s.execute(select(Institution)).scalars()}
        data = []
        for institution_id, bucket in rows.items():
            institution = institutions.get(institution_id)
            if institution is None:
                continue
            data.append({
                "Institution": institution.name,
                "Province": institution.province,
                "Type": institution.institution_type,
                "Amount_CAD": round(bucket["amount"], 2),
                "Award_Records": bucket["awards"],
                "Projects": len(bucket["projects"]),
            })
        return pd.DataFrame(data).sort_values("Amount_CAD", ascending=False) if data else pd.DataFrame()

    # ------------------------------------------------------------------
    def funding_by_year(self) -> pd.DataFrame:
        rows: dict[int | None, dict] = defaultdict(lambda: {"amount": 0.0, "awards": 0, "projects": set()})
        for award in self._awards:
            year = award.fiscal_year or award.award_year
            bucket = rows[year]
            bucket["amount"] += _amount(award)
            bucket["awards"] += 1
            if award.project_id:
                bucket["projects"].add(award.project_id)
        data = [{"Fiscal_Year": year, "Amount_CAD": round(bucket["amount"], 2),
                 "Award_Records": bucket["awards"], "Projects": len(bucket["projects"])}
                for year, bucket in rows.items()]
        return pd.DataFrame(data).sort_values("Fiscal_Year") if data else pd.DataFrame()

    # ------------------------------------------------------------------
    def coverage(self) -> pd.DataFrame:
        sources = list(self.s.execute(select(Source)).scalars())
        project_counts = dict(self.s.execute(
            select(Project.source_id, func.count()).group_by(Project.source_id)).all())
        award_counts = dict(self.s.execute(
            select(Award.source_id, func.count()).group_by(Award.source_id)).all())
        amounts: dict[str, float] = defaultdict(float)
        for award in self._awards:
            amounts[award.agency_source_id] += _amount(award)
        data = [{
            "Source_ID": source.source_id,
            "Group": source.group_code,
            "Source": source.name,
            "Acronym": source.acronym,
            "Status": source.status,
            "Access_Method": source.access_method,
            "Earliest_Year": source.earliest_year,
            "Latest_Year": source.latest_year,
            "Projects": project_counts.get(source.source_id, 0),
            "Award_Records": award_counts.get(source.source_id, 0),
            "Amount_CAD": round(amounts.get(source.source_id, 0.0), 2),
            "Limitations": source.limitations,
        } for source in sources]
        return pd.DataFrame(data).sort_values(["Group", "Source_ID"]) if data else pd.DataFrame()

    # ------------------------------------------------------------------
    def top_researchers(self, limit: int = 500) -> pd.DataFrame:
        rows = self.s.execute(
            select(Researcher, func.count(ResearcherProject.project_id).label("projects"))
            .join(ResearcherProject, ResearcherProject.researcher_id == Researcher.researcher_id)
            .group_by(Researcher.researcher_id)
            .order_by(func.count(ResearcherProject.project_id).desc())
            .limit(limit)
        ).all()
        role_rows = self.s.execute(
            select(ResearcherProject.researcher_id, ResearcherProject.role,
                   ResearcherProject.is_pi)).all()
        roles: dict[str, list] = defaultdict(list)
        for researcher_id, role, is_pi in role_rows:
            roles[researcher_id].append((role, is_pi))
        institutions = {i.institution_id: i.name for i in self.s.execute(select(Institution)).scalars()}
        data = []
        for researcher, projects in rows:
            data.append({
                "Researcher_ID": researcher.researcher_id,
                "Name": researcher.full_name,
                "Institution": institutions.get(researcher.institution_id),
                "Department": researcher.department,
                "ORCID": researcher.orcid,
                "Projects": projects,
                "PI_Roles": sum(1 for _, is_pi in roles.get(researcher.researcher_id, []) if is_pi),
                "Verification": researcher.verification_level,
                "Confidence": float(researcher.confidence) if researcher.confidence is not None else None,
            })
        return pd.DataFrame(data)

    # ------------------------------------------------------------------
    def projects_view(self) -> pd.DataFrame:
        projects = list(self.s.execute(select(Project)).scalars())
        institutions = {i.institution_id: i for i in self.s.execute(select(Institution)).scalars()}
        links = self.s.execute(
            select(ProjectInstitution.project_id, ProjectInstitution.institution_id,
                   ProjectInstitution.relationship_type)).all()
        primary: dict[str, str] = {}
        for project_id, institution_id, relationship in links:
            if relationship in {"host", "recipient"} or project_id not in primary:
                primary.setdefault(project_id, institution_id)
        classifications = {c.project_id: c for c in self.s.execute(
            select(ProjectClassification)).scalars()}
        pis = {}
        for link, researcher in self.s.execute(
                select(ResearcherProject, Researcher)
                .join(Researcher, Researcher.researcher_id == ResearcherProject.researcher_id)
                .where(ResearcherProject.is_pi.is_(True))).all():
            pis.setdefault(link.project_id, researcher.full_name)
        amount_by_project: dict[str, float] = defaultdict(float)
        years: dict[str, list[int]] = defaultdict(list)
        grants: dict[str, list[str]] = defaultdict(list)
        for award in self._awards:
            if award.project_id:
                amount_by_project[award.project_id] += _amount(award)
                if award.fiscal_year or award.award_year:
                    years[award.project_id].append(award.fiscal_year or award.award_year)
                if award.grant_identifier:
                    grants[award.project_id].append(award.grant_identifier)
        data = []
        for project in projects:
            institution = institutions.get(primary.get(project.project_id))
            cls = classifications.get(project.project_id)
            project_amount = amount_by_project.get(project.project_id)
            data.append({
                "Project_ID": project.project_id,
                "Title": project.title,
                "Title_EN": project.title_en,
                "Title_FR": project.title_fr,
                "Source_ID": project.source_id,
                "Institution": institution.name if institution else None,
                "Province": institution.province if institution else None,
                "PI": pis.get(project.project_id),
                "Main_Category": cls.main_category if cls else None,
                "Secondary_Categories": "; ".join(cls.secondary_categories or []) if cls else None,
                "Relevance_Score": float(cls.relevance_score) if cls and cls.relevance_score is not None else None,
                "Classification_Method": cls.classification_method if cls else None,
                "Amount_CAD": round(project_amount, 2) if project_amount is not None else None,
                "Fiscal_Years": ", ".join(str(y) for y in sorted(set(years.get(project.project_id, [])))),
                "Grant_IDs": ", ".join(sorted(set(grants.get(project.project_id, [])))),
                "Start_Date": project.start_date,
                "End_Date": project.end_date,
                "Status": project.status,
                "Verification_Level": project.verification_level,
                "Confidence": float(project.confidence) if project.confidence is not None else None,
                "Project_URL": project.project_url,
                "Notes": project.notes,
            })
        return pd.DataFrame(data)

    # ------------------------------------------------------------------
    def awards_view(self) -> pd.DataFrame:
        rows = self.s.execute(
            select(Award, Project.title).outerjoin(Project, Award.project_id == Project.project_id)
        ).all()
        data = []
        for award, title in rows:
            data.append({
                "Award_ID": award.award_id,
                "Project_ID": award.project_id,
                "Project_Title": title,
                "Agency": award.agency,
                "Source_ID": award.agency_source_id,
                "Program": award.program,
                "Amount": float(award.amount) if award.amount is not None else None,
                "Currency": award.currency,
                "Amount_CAD": float(award.amount_cad) if award.amount_cad is not None else None,
                "Amount_Type": award.amount_type,
                "Component_Key": award.component_key,
                "Award_Year": award.award_year,
                "Fiscal_Year": award.fiscal_year,
                "Grant_Identifier": award.grant_identifier,
                "Competition_Identifier": award.competition_identifier,
                "Evidence_Level": award.evidence_level,
                "Confidence": float(award.confidence) if award.confidence is not None else None,
                "Source_URL": award.source_url,
            })
        return pd.DataFrame(data)

    # ------------------------------------------------------------------
    def institutions_view(self) -> pd.DataFrame:
        funding = self.funding_by_institution()
        totals = funding.set_index("Institution")["Amount_CAD"].to_dict() if not funding.empty else {}
        project_counts = funding.set_index("Institution")["Projects"].to_dict() if not funding.empty else {}
        rows = []
        for institution in self.s.execute(select(Institution)).scalars():
            rows.append({
                "Institution_ID": institution.institution_id,
                "Name": institution.name,
                "Name_FR": institution.name_fr,
                "Type": institution.institution_type,
                "Province": institution.province,
                "City": institution.city,
                "Country": institution.country,
                "Website": institution.website,
                "Funded_Projects": project_counts.get(institution.name, 0),
                "Amount_CAD": totals.get(institution.name, 0.0),
            })
        return pd.DataFrame(rows).sort_values("Amount_CAD", ascending=False)

    # ------------------------------------------------------------------
    def partnerships_view(self) -> pd.DataFrame:
        rows = self.s.execute(
            select(Partnership, Project.title)
            .outerjoin(Project, Partnership.project_id == Project.project_id)
        ).all()
        data = []
        for partnership, title in rows:
            data.append({
                "Partnership_ID": partnership.partnership_id,
                "Partner": partnership.partner_name,
                "Partner_Type": partnership.partner_type,
                "Project_ID": partnership.project_id,
                "Project_Title": title,
                "Relationship_Type": partnership.relationship_type,
                "Contribution_Amount": float(partnership.contribution_amount)
                if partnership.contribution_amount is not None else None,
                "Currency": partnership.currency,
                "Contribution_Status": partnership.contribution_status,
                "Evidence_Level": partnership.evidence_level,
                "Source_ID": partnership.source_id,
                "Source_URL": partnership.source_url,
            })
        return pd.DataFrame(data)

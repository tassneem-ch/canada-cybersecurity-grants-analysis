"""Reusable, tested analysis queries for the funding database.

Every function takes a :class:`database.repository.Repository` and returns a
pandas ``DataFrame`` (or a small ``dict``). Nothing here writes to the
database.

Amount rules (shared with the workbook):

- :func:`analysis.summary.preferred_awards` selects one consistent award row
  per project/component: a published total wins over annual payments, so the
  two are never added together.
- Awards with no disclosed amount are excluded from money totals; they are
  never counted as zero.
- ``level_a_only`` (default) keeps official first-party award records only.
  Pass ``False`` to include derived Level B records.
- Multi-institution projects split their amount equally across linked
  institutions; multi-PI projects split equally across principal
  investigators. This keeps institution, province and PI totals additive and
  comparable with the overall total.
"""
from __future__ import annotations

from collections import defaultdict

import pandas as pd
from sqlalchemy import func, select

from analysis.summary import preferred_awards
from core.utils import normalize_text
from database.models import (
    Award,
    Institution,
    Partnership,
    Project,
    ProjectClassification,
    ProjectInstitution,
    ResearchCentre,
    Researcher,
    ResearcherProject,
    Source,
)
from database.repository import Repository

__all__ = [
    "award_amount",
    "normalize_province",
    "dataset_summary",
    "funding_by_year",
    "funding_by_funder",
    "funding_by_amount_type",
    "funding_by_category",
    "category_trends",
    "funding_by_institution",
    "funding_by_province",
    "top_researchers",
    "coverage_by_source",
    "missingness",
    "collaboration_edges",
    "cofunding",
]


def award_amount(award: Award) -> float:
    """Return the CAD amount used for analysis (never ``None``)."""
    value = award.amount_cad if award.amount_cad is not None else award.amount
    return float(value) if value is not None else 0.0


def _year(award: Award) -> int | None:
    return award.fiscal_year or award.award_year


def _project_levels(repo: Repository) -> dict[str, str]:
    """Map project id -> verification level (A/B/C)."""
    return {
        project_id: (level or "A")
        for project_id, level in repo.s.execute(
            select(Project.project_id, Project.verification_level)
        ).all()
    }


def _award_level(award: Award, levels: dict[str, str]) -> str:
    """Evidence level of an award, inherited from its project when linked."""
    if award.project_id and award.project_id in levels:
        return levels[award.project_id]
    return award.evidence_level or "A"


def _selected_awards(repo: Repository, *, level_a_only: bool = True) -> list[Award]:
    """Preferred awards, optionally restricted to Level A projects.

    Level follows the **project**, because derived labels (for example FRQ)
    are graded at project level even though their award rows are stored as
    first-party evidence.
    """
    awards = preferred_awards(repo)
    if level_a_only:
        levels = _project_levels(repo)
        awards = [a for a in awards if _award_level(a, levels) == "A"]
    return awards


# Common province spellings, abbreviations and encoding variants. Keys are
# accent-folded by :func:`core.utils.normalize_text`.
_PROVINCE_ALIASES = {
    "on": "Ontario",
    "ont": "Ontario",
    "ontario": "Ontario",
    "qc": "Quebec",
    "que": "Quebec",
    "quebec": "Quebec",
    "qu bec": "Quebec",
    "qubec": "Quebec",
    "ab": "Alberta",
    "alta": "Alberta",
    "alberta": "Alberta",
    "bc": "British Columbia",
    "british columbia": "British Columbia",
    "colombie britannique": "British Columbia",
    "mb": "Manitoba",
    "manitoba": "Manitoba",
    "sk": "Saskatchewan",
    "saskatchewan": "Saskatchewan",
    "ns": "Nova Scotia",
    "nova scotia": "Nova Scotia",
    "nouvelle ecosse": "Nova Scotia",
    "nb": "New Brunswick",
    "new brunswick": "New Brunswick",
    "nouveau brunswick": "New Brunswick",
    "nl": "Newfoundland and Labrador",
    "nfld": "Newfoundland and Labrador",
    "newfoundland": "Newfoundland and Labrador",
    "newfoundland and labrador": "Newfoundland and Labrador",
    "pe": "Prince Edward Island",
    "pei": "Prince Edward Island",
    "prince edward island": "Prince Edward Island",
    "yt": "Yukon",
    "yukon": "Yukon",
    "nt": "Northwest Territories",
    "nwt": "Northwest Territories",
    "northwest territories": "Northwest Territories",
    "nu": "Nunavut",
    "nunavut": "Nunavut",
    "outside of canada": "Outside Canada",
    "outside canada": "Outside Canada",
}

_KNOWN_PROVINCES = set(_PROVINCE_ALIASES.values()) | {"Unknown", "Outside Canada"}


def normalize_province(value: str | None, country: str | None = None) -> str:
    """Return a canonical Canadian province/territory label.

    Institutions outside Canada are grouped as ``Outside Canada`` when a
    non-Canadian ``country`` is known. Unknown or blank values become
    ``Unknown`` rather than being guessed. Abbreviations and common encoding
    variants are folded, but the original record is never modified.
    """
    if country and normalize_text(country) not in {"canada", "ca"}:
        return "Outside Canada"
    key = normalize_text(value)
    if not key:
        return "Unknown"
    if key in _PROVINCE_ALIASES:
        return _PROVINCE_ALIASES[key]
    # Return the cleaned original when it is not a recognised Canadian label
    # rather than forcing it into a province.
    return str(value).strip()


def _share(values: pd.Series) -> pd.Series:
    total = values.sum()
    if total <= 0:
        return pd.Series(float("nan"), index=values.index)
    return values / total * 100


# ---------------------------------------------------------------------------
# Time, funder and amount type
# ---------------------------------------------------------------------------
def funding_by_year(repo: Repository, *, level_a_only: bool = True) -> pd.DataFrame:
    """Preferred-award totals by fiscal year (or award year as fallback)."""
    rows: dict[int | None, dict] = defaultdict(
        lambda: {"amount": 0.0, "awards": 0, "projects": set()}
    )
    for award in _selected_awards(repo, level_a_only=level_a_only):
        bucket = rows[_year(award)]
        bucket["amount"] += award_amount(award)
        bucket["awards"] += 1
        if award.project_id:
            bucket["projects"].add(award.project_id)
    data = [
        {
            "Fiscal_Year": year,
            "Amount_CAD": round(bucket["amount"], 2),
            "Award_Records": bucket["awards"],
            "Projects": len(bucket["projects"]),
        }
        for year, bucket in rows.items()
    ]
    columns = ["Fiscal_Year", "Amount_CAD", "Award_Records", "Projects", "Share_Pct"]
    frame = pd.DataFrame(data, columns=columns)
    if frame.empty:
        return frame
    frame = frame.sort_values("Fiscal_Year").reset_index(drop=True)
    frame["Share_Pct"] = _share(frame["Amount_CAD"]).round(2)
    return frame


def funding_by_funder(repo: Repository, *, level_a_only: bool = True) -> pd.DataFrame:
    """Preferred-award totals by funding agency/source."""
    names = {
        source.source_id: source.name
        for source in repo.s.execute(select(Source)).scalars()
    }
    rows: dict[str, dict] = defaultdict(
        lambda: {"amount": 0.0, "awards": 0, "projects": set()}
    )
    for award in _selected_awards(repo, level_a_only=level_a_only):
        key = award.agency_source_id or award.agency
        bucket = rows[key]
        bucket["amount"] += award_amount(award)
        bucket["awards"] += 1
        if award.project_id:
            bucket["projects"].add(award.project_id)
    data = [
        {
            "Source_ID": key,
            "Funder": names.get(key, key),
            "Amount_CAD": round(bucket["amount"], 2),
            "Award_Records": bucket["awards"],
            "Projects": len(bucket["projects"]),
        }
        for key, bucket in rows.items()
    ]
    frame = pd.DataFrame(
        data,
        columns=["Source_ID", "Funder", "Amount_CAD", "Award_Records", "Projects", "Share_Pct"],
    )
    if frame.empty:
        return frame
    frame = frame.sort_values("Amount_CAD", ascending=False).reset_index(drop=True)
    frame["Share_Pct"] = _share(frame["Amount_CAD"]).round(2)
    return frame


def funding_by_amount_type(repo: Repository, *, level_a_only: bool = True) -> pd.DataFrame:
    """Preferred-award totals by ``amount_type``.

    Mixing annual expenditures and total commitments is not like-for-like, so
    this table makes the composition explicit.
    """
    rows: dict[str, dict] = defaultdict(
        lambda: {"amount": 0.0, "awards": 0, "projects": set()}
    )
    for award in _selected_awards(repo, level_a_only=level_a_only):
        key = award.amount_type or "unspecified"
        bucket = rows[key]
        bucket["amount"] += award_amount(award)
        bucket["awards"] += 1
        if award.project_id:
            bucket["projects"].add(award.project_id)
    data = [
        {
            "Amount_Type": key,
            "Amount_CAD": round(bucket["amount"], 2),
            "Award_Records": bucket["awards"],
            "Projects": len(bucket["projects"]),
        }
        for key, bucket in rows.items()
    ]
    frame = pd.DataFrame(
        data,
        columns=["Amount_Type", "Amount_CAD", "Award_Records", "Projects", "Share_Pct"],
    )
    if frame.empty:
        return frame
    frame = frame.sort_values("Amount_CAD", ascending=False).reset_index(drop=True)
    frame["Share_Pct"] = _share(frame["Amount_CAD"]).round(2)
    return frame


# ---------------------------------------------------------------------------
# Categories
# ---------------------------------------------------------------------------
def _project_categories(repo: Repository) -> dict[str, str]:
    return dict(
        repo.s.execute(
            select(
                ProjectClassification.project_id,
                ProjectClassification.main_category,
            )
        ).all()
    )


def funding_by_category(repo: Repository, *, level_a_only: bool = True) -> pd.DataFrame:
    """Preferred-award totals by main cybersecurity category."""
    categories = _project_categories(repo)
    rows: dict[str, dict] = defaultdict(
        lambda: {"amount": 0.0, "awards": 0, "projects": set()}
    )
    for award in _selected_awards(repo, level_a_only=level_a_only):
        key = categories.get(award.project_id) or "unclassified"
        bucket = rows[key]
        bucket["amount"] += award_amount(award)
        bucket["awards"] += 1
        if award.project_id:
            bucket["projects"].add(award.project_id)
    data = [
        {
            "Category": key,
            "Amount_CAD": round(bucket["amount"], 2),
            "Award_Records": bucket["awards"],
            "Projects": len(bucket["projects"]),
        }
        for key, bucket in rows.items()
    ]
    frame = pd.DataFrame(
        data,
        columns=["Category", "Amount_CAD", "Award_Records", "Projects", "Share_Pct"],
    )
    if frame.empty:
        return frame
    frame = frame.sort_values("Amount_CAD", ascending=False).reset_index(drop=True)
    frame["Share_Pct"] = _share(frame["Amount_CAD"]).round(2)
    return frame


def category_trends(repo: Repository, *, level_a_only: bool = True) -> pd.DataFrame:
    """Preferred-award totals by fiscal year and main category."""
    categories = _project_categories(repo)
    rows: dict[tuple[int | None, str], dict] = defaultdict(
        lambda: {"amount": 0.0, "projects": set()}
    )
    for award in _selected_awards(repo, level_a_only=level_a_only):
        key = (_year(award), categories.get(award.project_id) or "unclassified")
        rows[key]["amount"] += award_amount(award)
        if award.project_id:
            rows[key]["projects"].add(award.project_id)
    data = [
        {
            "Fiscal_Year": year,
            "Category": category,
            "Amount_CAD": round(bucket["amount"], 2),
            "Projects": len(bucket["projects"]),
        }
        for (year, category), bucket in rows.items()
    ]
    frame = pd.DataFrame(
        data, columns=["Fiscal_Year", "Category", "Amount_CAD", "Projects"]
    )
    if frame.empty:
        return frame
    return frame.sort_values(["Fiscal_Year", "Amount_CAD"], ascending=[True, False]) \
        .reset_index(drop=True)


# ---------------------------------------------------------------------------
# Institutions and geography
# ---------------------------------------------------------------------------
def _institution_lookup(repo: Repository) -> dict[str, Institution]:
    return {
        institution.institution_id: institution
        for institution in repo.s.execute(select(Institution)).scalars()
    }


def _project_institution_map(repo: Repository) -> dict[str, set[str]]:
    mapping: dict[str, set[str]] = defaultdict(set)
    for project_id, institution_id in repo.s.execute(
        select(
            ProjectInstitution.project_id,
            ProjectInstitution.institution_id,
        )
    ).all():
        mapping[project_id].add(institution_id)
    return mapping


def _attributed_institution_amounts(
    repo: Repository, *, level_a_only: bool = True
) -> dict[str, dict]:
    """Split each project's preferred amount equally across its institutions."""
    mapping = _project_institution_map(repo)
    rows: dict[str, dict] = defaultdict(
        lambda: {"amount": 0.0, "awards": 0, "projects": set()}
    )
    for award in _selected_awards(repo, level_a_only=level_a_only):
        institutions = mapping.get(award.project_id or "", set())
        if not institutions:
            continue
        share = award_amount(award) / len(institutions)
        for institution_id in institutions:
            bucket = rows[institution_id]
            bucket["amount"] += share
            bucket["awards"] += 1
            if award.project_id:
                bucket["projects"].add(award.project_id)
    return rows


def _institution_records(
    repo: Repository, *, level_a_only: bool = True
) -> list[dict]:
    """Institution attribution rows, including private project sets."""
    rows = _attributed_institution_amounts(repo, level_a_only=level_a_only)
    lookup = _institution_lookup(repo)
    records = []
    for institution_id, bucket in rows.items():
        institution = lookup.get(institution_id)
        if institution is None:
            continue
        records.append(
            {
                "Institution": institution.name,
                "Province": normalize_province(
                    institution.province, institution.country
                ),
                "Country": institution.country,
                "Type": institution.institution_type,
                "Amount_CAD": round(bucket["amount"], 2),
                "Award_Records": bucket["awards"],
                "Projects": len(bucket["projects"]),
                "_projects": set(bucket["projects"]),
            }
        )
    return records


def funding_by_institution(
    repo: Repository, *, level_a_only: bool = True
) -> pd.DataFrame:
    """Preferred-award totals attributed to institutions (equal split)."""
    columns = [
        "Institution",
        "Province",
        "Country",
        "Type",
        "Amount_CAD",
        "Award_Records",
        "Projects",
    ]
    records = _institution_records(repo, level_a_only=level_a_only)
    frame = pd.DataFrame(
        [{key: record[key] for key in columns} for record in records],
        columns=columns,
    )
    if frame.empty:
        return pd.DataFrame(columns=columns + ["Share_Pct"])
    frame = frame.sort_values("Amount_CAD", ascending=False).reset_index(drop=True)
    frame["Share_Pct"] = _share(frame["Amount_CAD"]).round(2)
    return frame


def funding_by_province(repo: Repository, *, level_a_only: bool = True) -> pd.DataFrame:
    """Preferred-award totals attributed to provinces (via institutions).

    Provinces are canonicalised with :func:`normalize_province`; non-Canadian
    institutions are grouped as ``Outside Canada``. Projects linked to
    institutions in more than one province are counted once per province,
    while amounts are split at the institution level.
    """
    columns = ["Province", "Amount_CAD", "Award_Records", "Projects", "Share_Pct"]
    records = _institution_records(repo, level_a_only=level_a_only)
    if not records:
        return pd.DataFrame(columns=columns)
    grouped: dict[str, dict] = defaultdict(
        lambda: {"amount": 0.0, "awards": 0, "projects": set()}
    )
    for record in records:
        label = record["Province"]
        if label not in _KNOWN_PROVINCES:
            # Some foreign institutions carry a US state in ``province`` with a
            # default country of Canada. Group them transparently rather than
            # guessing a province.
            label = "Other / unrecognised"
        bucket = grouped[label]
        bucket["amount"] += record["Amount_CAD"]
        bucket["awards"] += record["Award_Records"]
        bucket["projects"] |= record["_projects"]
    frame = pd.DataFrame(
        [
            {
                "Province": province,
                "Amount_CAD": round(bucket["amount"], 2),
                "Award_Records": bucket["awards"],
                "Projects": len(bucket["projects"]),
            }
            for province, bucket in grouped.items()
        ],
        columns=columns[:4],
    )
    frame = frame.sort_values("Amount_CAD", ascending=False).reset_index(drop=True)
    frame["Share_Pct"] = _share(frame["Amount_CAD"]).round(2)
    return frame


# ---------------------------------------------------------------------------
# Researchers
# ---------------------------------------------------------------------------
def top_researchers(
    repo: Repository, limit: int = 50, *, level_a_only: bool = True
) -> pd.DataFrame:
    """Preferred-award totals attributed to principal investigators.

    A project with multiple PIs splits its amount equally so the PI table does
    not double count against the overall total.
    """
    pis: dict[str, set[str]] = defaultdict(set)
    for researcher_id, project_id in repo.s.execute(
        select(
            ResearcherProject.researcher_id,
            ResearcherProject.project_id,
        ).where(ResearcherProject.is_pi.is_(True))
    ).all():
        pis[project_id].add(researcher_id)

    rows: dict[str, dict] = defaultdict(
        lambda: {"amount": 0.0, "projects": set()}
    )
    for award in _selected_awards(repo, level_a_only=level_a_only):
        researchers = pis.get(award.project_id or "", set())
        if not researchers:
            continue
        share = award_amount(award) / len(researchers)
        for researcher_id in researchers:
            rows[researcher_id]["amount"] += share
            if award.project_id:
                rows[researcher_id]["projects"].add(award.project_id)

    researchers = {
        researcher.researcher_id: researcher
        for researcher in repo.s.execute(select(Researcher)).scalars()
    }
    institutions = {
        institution.institution_id: institution.name
        for institution in repo.s.execute(select(Institution)).scalars()
    }
    data = []
    for researcher_id, bucket in rows.items():
        researcher = researchers.get(researcher_id)
        if researcher is None:
            continue
        data.append(
            {
                "Researcher_ID": researcher_id,
                "Name": researcher.full_name,
                "Institution": institutions.get(researcher.institution_id),
                "Projects": len(bucket["projects"]),
                "Amount_CAD": round(bucket["amount"], 2),
            }
        )
    frame = pd.DataFrame(
        data,
        columns=["Researcher_ID", "Name", "Institution", "Projects", "Amount_CAD", "Share_Pct"],
    )
    if frame.empty:
        return frame
    frame = frame.sort_values("Amount_CAD", ascending=False).head(limit) \
        .reset_index(drop=True)
    frame["Share_Pct"] = _share(frame["Amount_CAD"]).round(2)
    return frame


# ---------------------------------------------------------------------------
# Coverage and missingness
# ---------------------------------------------------------------------------
def coverage_by_source(repo: Repository, *, level_a_only: bool = False) -> pd.DataFrame:
    """Per-source status, coverage window and collected volume.

    Coverage reports what was actually collected, so it includes Level B
    amounts by default. Pass ``level_a_only=True`` for a Level A-only view.
    """
    project_counts = dict(
        repo.s.execute(
            select(Project.source_id, func.count()).group_by(Project.source_id)
        ).all()
    )
    award_counts = dict(
        repo.s.execute(
            select(Award.source_id, func.count()).group_by(Award.source_id)
        ).all()
    )
    amounts: dict[str, float] = defaultdict(float)
    for award in _selected_awards(repo, level_a_only=level_a_only):
        amounts[award.agency_source_id] += award_amount(award)
    data = []
    for source in repo.s.execute(select(Source)).scalars():
        data.append(
            {
                "Source_ID": source.source_id,
                "Group": source.group_code,
                "Source": source.name,
                "Status": source.status,
                "Access_Method": source.access_method,
                "Earliest_Year": source.earliest_year,
                "Latest_Year": source.latest_year,
                "Projects": project_counts.get(source.source_id, 0),
                "Award_Records": award_counts.get(source.source_id, 0),
                "Amount_CAD": round(amounts.get(source.source_id, 0.0), 2),
                "Limitations": source.limitations,
            }
        )
    frame = pd.DataFrame(data)
    if frame.empty:
        return frame
    return frame.sort_values(["Group", "Source_ID"]).reset_index(drop=True)


def missingness(repo: Repository) -> pd.DataFrame:
    """Count missing or unlinked fields that affect analysis quality."""
    project_total = repo.s.execute(select(func.count()).select_from(Project)).scalar() or 0
    award_total = repo.s.execute(select(func.count()).select_from(Award)).scalar() or 0
    researcher_total = (
        repo.s.execute(select(func.count()).select_from(Researcher)).scalar() or 0
    )

    def _count(stmt) -> int:
        return int(repo.s.execute(stmt).scalar() or 0)

    linked_projects = _count(select(func.count(func.distinct(ProjectInstitution.project_id))))
    linked_researchers = _count(
        select(func.count(func.distinct(ResearcherProject.project_id)))
    )

    rows = [
        ("Project title missing", project_total,
         _count(select(func.count()).select_from(Project).where(
             (Project.title.is_(None)) | (Project.title == "")))),
        ("Project start date missing", project_total,
         _count(select(func.count()).select_from(Project).where(
             Project.start_date.is_(None)))),
        ("Project has no institution link", project_total,
         max(project_total - linked_projects, 0)),
        ("Project has no researcher link", project_total,
         max(project_total - linked_researchers, 0)),
        ("Award amount missing", award_total,
         _count(select(func.count()).select_from(Award).where(
             Award.amount.is_(None) & Award.amount_cad.is_(None)))),
        ("Award fiscal year missing", award_total,
         _count(select(func.count()).select_from(Award).where(
             Award.fiscal_year.is_(None) & Award.award_year.is_(None)))),
        ("Award grant identifier missing", award_total,
         _count(select(func.count()).select_from(Award).where(
             Award.grant_identifier.is_(None)))),
        ("Researcher ORCID missing", researcher_total,
         _count(select(func.count()).select_from(Researcher).where(
             Researcher.orcid.is_(None)))),
    ]
    frame = pd.DataFrame(rows, columns=["Field", "Total", "Missing"])
    totals = frame["Total"].astype(float)
    frame["Missing_Pct"] = (
        frame["Missing"].astype(float) / totals.where(totals > 0) * 100
    ).round(2)
    return frame


# ---------------------------------------------------------------------------
# Collaboration and co-funding
# ---------------------------------------------------------------------------
def collaboration_edges(repo: Repository) -> pd.DataFrame:
    """Undirected institution pairs that share at least one project."""
    mapping = _project_institution_map(repo)
    project_amounts: dict[str, float] = defaultdict(float)
    for award in _selected_awards(repo):
        project_amounts[award.project_id or ""] += award_amount(award)

    edges: dict[tuple[str, str], dict] = defaultdict(
        lambda: {"projects": set(), "amount": 0.0}
    )
    for project_id, institutions in mapping.items():
        ordered = sorted(institutions)
        if len(ordered) < 2:
            continue
        share = project_amounts.get(project_id, 0.0) / len(ordered)
        for i, left in enumerate(ordered):
            for right in ordered[i + 1:]:
                edge = edges[(left, right)]
                edge["projects"].add(project_id)
                edge["amount"] += share

    lookup = _institution_lookup(repo)
    data = []
    for (left, right), edge in edges.items():
        data.append(
            {
                "Institution_A": lookup[left].name if left in lookup else left,
                "Institution_B": lookup[right].name if right in lookup else right,
                "Projects": len(edge["projects"]),
                "Amount_CAD": round(edge["amount"], 2),
            }
        )
    frame = pd.DataFrame(
        data, columns=["Institution_A", "Institution_B", "Projects", "Amount_CAD"]
    )
    if frame.empty:
        return frame
    return frame.sort_values("Projects", ascending=False).reset_index(drop=True)


def cofunding(repo: Repository, *, level_a_only: bool = True) -> pd.DataFrame:
    """Projects supported by more than one funder."""
    funders: dict[str, set[str]] = defaultdict(set)
    amounts: dict[str, float] = defaultdict(float)
    for award in _selected_awards(repo, level_a_only=level_a_only):
        if not award.project_id:
            continue
        funders[award.project_id].add(award.agency_source_id or award.agency)
        amounts[award.project_id] += award_amount(award)
    multi = {pid: names for pid, names in funders.items() if len(names) > 1}
    if not multi:
        return pd.DataFrame(
            columns=["Project_ID", "Title", "Funders", "Funder_Count", "Amount_CAD"]
        )
    titles = dict(
        repo.s.execute(
            select(Project.project_id, Project.title).where(
                Project.project_id.in_(multi)
            )
        ).all()
    )
    data = [
        {
            "Project_ID": project_id,
            "Title": titles.get(project_id),
            "Funders": "; ".join(sorted(names)),
            "Funder_Count": len(names),
            "Amount_CAD": round(amounts.get(project_id, 0.0), 2),
        }
        for project_id, names in multi.items()
    ]
    return (
        pd.DataFrame(data)
        .sort_values(["Funder_Count", "Amount_CAD"], ascending=False)
        .reset_index(drop=True)
    )


# ---------------------------------------------------------------------------
# Headline summary
# ---------------------------------------------------------------------------
def dataset_summary(repo: Repository) -> dict:
    """Return the headline metrics used by reports and the dashboard."""
    def _count(model) -> int:
        return int(repo.s.execute(select(func.count()).select_from(model)).scalar() or 0)

    all_awards = preferred_awards(repo)
    total = sum(award_amount(award) for award in all_awards)
    levels = _project_levels(repo)
    level_a = sum(
        award_amount(award) for award in all_awards
        if _award_level(award, levels) == "A"
    )
    level_b = total - level_a
    years = [year for year in (_year(award) for award in all_awards) if year]
    return {
        "projects": _count(Project),
        "awards": _count(Award),
        "preferred_awards": len(all_awards),
        "researchers": _count(Researcher),
        "institutions": _count(Institution),
        "partnerships": _count(Partnership),
        "research_centres": _count(ResearchCentre),
        "sources": _count(Source),
        "preferred_total_cad": round(total, 2),
        "level_a_total_cad": round(level_a, 2),
        "level_b_total_cad": round(level_b, 2),
        "earliest_year": min(years) if years else None,
        "latest_year": max(years) if years else None,
    }

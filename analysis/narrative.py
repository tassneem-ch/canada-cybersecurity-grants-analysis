"""Generate the Phase 2 analysis report and its headline tables.

The report is built only from :mod:`analysis.queries` and
:mod:`analysis.metrics`. Every number can be regenerated with
``python main.py analysis``. No value is typed by hand and no undisclosed
amount is imputed.
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd

from analysis import queries
from analysis.metrics import concentration, growth_table
from database.repository import Repository

ROOT = Path(__file__).resolve().parents[1]
DEFAULT_DIR = ROOT / "reports" / "analysis"
DEFAULT_REPORT = ROOT / "reports" / "ANALYSIS_REPORT.md"

#: Award records below this threshold at the tail of the series are treated as
#: partial/forward-looking years rather than complete fiscal years.
COMPLETE_YEAR_MIN_AWARDS = 100


def _category_labels() -> dict[str, str]:
    path = ROOT / "config" / "keywords_en.json"
    try:
        payload = json.loads(path.read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return {
        key: value.get("label", key)
        for key, value in payload.get("categories", {}).items()
    }


def _fmt(value) -> str:
    if value is None:
        return ""
    try:
        if pd.isna(value):
            return ""
    except (TypeError, ValueError):
        pass
    if isinstance(value, bool):
        return "yes" if value else "no"
    name = type(value).__name__
    if isinstance(value, int) or name in {"int64", "int32"}:
        return f"{int(value):,}"
    if isinstance(value, float) or name in {"float64", "float32"}:
        return f"{float(value):,.2f}"
    return str(value).replace("|", "\\|")


def _table(
    frame: pd.DataFrame | None,
    columns: list[str] | None = None,
    rows: int | None = None,
    rename: dict[str, str] | None = None,
) -> str:
    if frame is None or frame.empty:
        return "_No records._"
    view = frame.copy()
    if columns:
        view = view[[column for column in columns if column in view.columns]]
    if rows:
        view = view.head(rows)
    if rename:
        view = view.rename(columns=rename)
    if not view.columns.is_unique:
        raise ValueError(f"duplicate columns in table: {list(view.columns)}")
    lines = [
        "| " + " | ".join(str(column) for column in view.columns) + " |",
        "|" + "|".join("---" for _ in view.columns) + "|",
    ]
    # ``to_dict("records")`` preserves per-column dtypes; ``iterrows`` would
    # upcast integer years to floats when a row also contains amounts.
    for record in view.to_dict("records"):
        cells = []
        for column in view.columns:
            value = record[column]
            if "year" in str(column).lower() and value is not None and not pd.isna(value):
                cells.append(str(int(value)))
            else:
                cells.append(_fmt(value))
        lines.append("| " + " | ".join(cells) + " |")
    return "\n".join(lines)


def _partial_years(by_year: pd.DataFrame) -> list[int]:
    if by_year.empty:
        return []
    complete = by_year[by_year["Award_Records"] >= COMPLETE_YEAR_MIN_AWARDS]
    if complete.empty:
        return []
    latest = int(complete["Fiscal_Year"].max())
    return sorted(
        int(year) for year in by_year["Fiscal_Year"] if int(year) > latest
    )


class AnalysisReport:
    """Build ``reports/ANALYSIS_REPORT.md`` and ``reports/analysis/*.csv``."""

    def __init__(self, repo: Repository):
        self.repo = repo

    def generate(
        self,
        output_dir: Path | None = None,
        report_path: Path | None = None,
    ) -> list[Path]:
        output_dir = Path(output_dir or DEFAULT_DIR)
        report_path = Path(report_path or DEFAULT_REPORT)
        output_dir.mkdir(parents=True, exist_ok=True)

        labels = _category_labels()
        summary = queries.dataset_summary(self.repo)
        by_year = queries.funding_by_year(self.repo)
        by_funder = queries.funding_by_funder(self.repo)
        by_funder_all = queries.funding_by_funder(self.repo, level_a_only=False)
        by_amount_type = queries.funding_by_amount_type(self.repo)
        by_category = queries.funding_by_category(self.repo)
        cat_trends = queries.category_trends(self.repo)
        institutions = queries.funding_by_institution(self.repo)
        provinces = queries.funding_by_province(self.repo)
        researchers = queries.top_researchers(self.repo, limit=20)
        cofunding = queries.cofunding(self.repo)
        edges = queries.collaboration_edges(self.repo)
        coverage = queries.coverage_by_source(self.repo)
        missing = queries.missingness(self.repo)
        growth = growth_table(by_year, base_year=2000) if 2000 in set(
            by_year.get("Fiscal_Year", [])
        ) else growth_table(by_year)

        if not by_category.empty:
            by_category = by_category.assign(
                Category_Label=by_category["Category"].map(labels).fillna(
                    by_category["Category"]
                )
            )
        if not cat_trends.empty:
            cat_trends = cat_trends.assign(
                Category_Label=cat_trends["Category"].map(labels).fillna(
                    cat_trends["Category"]
                )
            )

        partial_years = _partial_years(by_year)
        institution_concentration = concentration(
            institutions["Amount_CAD"]
        ) if not institutions.empty else {}
        province_concentration = concentration(
            provinces["Amount_CAD"], top_n=3
        ) if not provinces.empty else {}

        inst_hhi = institution_concentration.get("hhi", float("nan"))
        inst_gini = institution_concentration.get("gini", float("nan"))
        inst_top10 = institution_concentration.get("top_10_share", float("nan")) * 100
        inst_total = institution_concentration.get("total", 0.0)
        inst_count = institution_concentration.get("n", 0)
        prov_hhi = province_concentration.get("hhi", float("nan"))
        prov_gini = province_concentration.get("gini", float("nan"))
        prov_top3 = province_concentration.get("top_3_share", float("nan")) * 100

        group_summary = pd.DataFrame()
        if not coverage.empty:
            active = coverage[coverage["Projects"] > 0].copy()
            if not active.empty:
                group_summary = (
                    active.groupby("Group", as_index=False)
                    .agg(
                        Sources=("Source_ID", "count"),
                        Projects=("Projects", "sum"),
                        Award_Records=("Award_Records", "sum"),
                        Amount_CAD=("Amount_CAD", "sum"),
                    )
                    .sort_values("Amount_CAD", ascending=False)
                )
                group_summary["Amount_CAD"] = group_summary["Amount_CAD"].round(2)
                group_summary["Share_Pct"] = (
                    group_summary["Amount_CAD"]
                    / group_summary["Amount_CAD"].sum()
                    * 100
                ).round(2)

        tables = {
            "funding_by_year.csv": by_year,
            "funding_by_funder.csv": by_funder,
            "funding_by_amount_type.csv": by_amount_type,
            "funding_by_category.csv": by_category,
            "category_trends.csv": cat_trends,
            "funding_by_institution.csv": institutions,
            "funding_by_province.csv": provinces,
            "top_researchers.csv": researchers,
            "cofunding.csv": cofunding,
            "collaboration_edges.csv": edges,
            "coverage_by_source.csv": coverage,
            "missingness.csv": missing,
            "growth_table_2000.csv": growth,
        }
        written: list[Path] = []
        for filename, frame in tables.items():
            path = output_dir / filename
            frame.to_csv(path, index=False, encoding="utf-8-sig")
            written.append(path)

        now = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")
        latest_years = by_year.tail(10).copy() if not by_year.empty else by_year
        if partial_years:
            if len(partial_years) == 1:
                years_text = str(partial_years[0])
            else:
                years_text = (
                    ", ".join(str(year) for year in partial_years[:-1])
                    + " and "
                    + str(partial_years[-1])
                )
            partial_note = (
                f"Fiscal years {years_text} contain only partial or "
                "forward-committed records and are **not** comparable with "
                "complete years."
            )
        else:
            partial_note = "All years in the series have a substantial number of records."

        report = f"""# Canadian Cybersecurity Research Funding — Analysis Report

Generated: {now}

Database snapshot: **{summary['projects']:,} projects**, **{summary['awards']:,} award records**,
**{summary['researchers']:,} researchers**, **{summary['institutions']:,} institutions**,
**{summary['sources']:,} registered sources**. Fiscal years
{summary['earliest_year']}–{summary['latest_year']}.

This report is generated from `data/db/ccrf.sqlite` by `python main.py analysis`.
Every figure below is reproducible from the query layer in `analysis/queries.py`.
Amounts are **observed award values**, not a census of all Canadian cybersecurity
research spending.

> **Amount rule.** Preferred-award totals use one consistent row per project:
> a published total wins over annual payments, so the two are never added.
> Undisclosed amounts are excluded, never counted as zero.

## 1. Headline metrics

| Metric | Value |
|---|---|
| Projects | {summary['projects']:,} |
| Award records | {summary['awards']:,} |
| Preferred award rows used in totals | {summary['preferred_awards']:,} |
| Researchers | {summary['researchers']:,} |
| Institutions | {summary['institutions']:,} |
| Partnerships | {summary['partnerships']:,} |
| Research centres (discovery) | {summary['research_centres']:,} |
| Preferred-award total | CAD {summary['preferred_total_cad']:,.2f} |
| Level A total (official first-party records) | CAD {summary['level_a_total_cad']:,.2f} |
| Level B total (derived FRQ labels) | CAD {summary['level_b_total_cad']:,.2f} |

Level A records alone drive definitive rankings. Level B records are shown
separately and are **not** mixed into the Level A total.

## 2. What the data covers

{_table(group_summary, rename={"Group": "Source group", "Amount_CAD": "Amount (CAD)", "Share_Pct": "Share (%)"})}

Only sources with at least one collected project are shown. The full 38-source
registry, including blocked and discovery-only sources, is in
`reports/SCRAPER_STATUS_REPORT.md` and `data/exports/SOURCE_INVENTORY.xlsx`.

Sources with collected awards (all evidence levels, including Level B FRQ):

{_table(by_funder_all[['Source_ID', 'Funder', 'Projects', 'Award_Records', 'Amount_CAD', 'Share_Pct']], rename={"Amount_CAD": "Amount (CAD)", "Share_Pct": "Share (%)"})}

## 3. Funding over time

{partial_note}

{_table(latest_years, rename={"Amount_CAD": "Amount (CAD)", "Share_Pct": "Share (%)"})}

Indexed series (2000 = 100) and year-over-year growth:

{_table(growth.tail(12), rename={"Amount_CAD": "Amount (CAD)", "YoY_Growth_Pct": "YoY (%)", "Index": "Index (2000=100)"})}

The series mixes annual expenditures (NSERC, SSHRC, CIHR payments) with total
commitments (NCC, GC agreements, CIHR totals). It is a consistent sum of the
best available figure per project, not an inflation-adjusted or like-for-like
comparison.

## 4. Funders and amount types

{_table(by_funder[['Source_ID', 'Funder', 'Projects', 'Award_Records', 'Amount_CAD', 'Share_Pct']], rename={"Amount_CAD": "Amount (CAD)", "Share_Pct": "Share (%)"})}

FRQ (Level B, derived labels) is excluded from this Level A table and appears
only in the all-level coverage table above.

{_table(by_amount_type, rename={"Amount_CAD": "Amount (CAD)", "Share_Pct": "Share (%)"})}

Annual expenditures and total commitments cannot be added as if they were the
same measure. The amount-type table makes the composition explicit.

## 5. Categories

{_table(by_category[['Category_Label', 'Category', 'Projects', 'Award_Records', 'Amount_CAD', 'Share_Pct']], rows=12, rename={"Category_Label": "Category", "Category": "Key", "Amount_CAD": "Amount (CAD)", "Share_Pct": "Share (%)"})}

`emerging` is a residual bucket for projects that match cybersecurity language
but not a specific sub-category; it should not be read as a technology area.

Category totals over time are exported to `reports/analysis/category_trends.csv`.

## 6. Institutions and concentration

{_table(institutions[['Institution', 'Province', 'Type', 'Projects', 'Award_Records', 'Amount_CAD', 'Share_Pct']], rows=15, rename={"Amount_CAD": "Amount (CAD)", "Share_Pct": "Share (%)"})}

Institution concentration across {inst_count:,} funded institutions:

| Metric | Value |
|---|---|
| Total attributed | CAD {inst_total:,.2f} |
| HHI (0–1) | {inst_hhi:.4f} |
| Gini (0 = equal) | {inst_gini:.4f} |
| Top-10 share | {inst_top10:.2f}% |

Multi-institution projects split their amount equally across linked
institutions, so institution totals are additive with the overall total.

## 7. Geography

{_table(provinces, rename={"Amount_CAD": "Amount (CAD)", "Share_Pct": "Share (%)"})}

Province labels are canonicalised (`ON` → Ontario, `Qu?bec` → Quebec).
Institutions outside Canada are grouped as **Outside Canada**; values that
cannot be mapped to a province are grouped as **Other / unrecognised** rather
than guessed. `Unknown` is a large bucket because some funders do not publish
an institution province.

Province concentration across displayed groups:

| Metric | Value |
|---|---|
| HHI (0–1) | {prov_hhi:.4f} |
| Gini (0 = equal) | {prov_gini:.4f} |
| Top-3 share | {prov_top3:.2f}% |

## 8. Researchers

{_table(researchers[['Name', 'Institution', 'Projects', 'Amount_CAD', 'Share_Pct']], rows=12, rename={"Amount_CAD": "Amount (CAD)", "Share_Pct": "Share (%)"})}

PI attribution splits a project's amount equally across its principal
investigators. Researcher names come from award records and have not all been
disambiguated; the review queue still contains unresolved pairs. A few rows are
institution names rather than people (for example `Concordia University`), so
treat this table as a starting point for review, not a definitive ranking.

## 9. Collaboration and co-funding

Projects with more than one funder: **{len(cofunding):,}**.

{_table(cofunding[['Title', 'Funders', 'Funder_Count', 'Amount_CAD']], rows=10, rename={"Funder_Count": "Funder count", "Amount_CAD": "Amount (CAD)"})}

Top institution collaboration pairs:

{_table(edges, rows=10, rename={"Amount_CAD": "Amount (CAD)"})}

## 10. Data quality

{_table(missing, rename={"Missing_Pct": "Missing (%)"})}

Key gaps:

- Award amounts are fully disclosed in the collected records.
- Project start dates are missing for most records; use fiscal year for trends.
- ORCID coverage is very low, so researcher identity resolution relies on name
  and institution matching.
- Some institutions have no province, which drives the `Unknown` geography bucket.

## 11. What the data can and cannot say

**Can say**

- Which funders, institutions, categories and provinces account for the
  observed award value, with explicit evidence levels.
- How the observed series changes over time and how concentrated it is.
- Which projects have more than one funder or more than one institution.

**Cannot say**

- Total Canadian cybersecurity research spending. CFI, NRC's own site, several
  provincial programs and industry sources are blocked or publish no
  award-level data.
- Like-for-like funder comparisons without accounting for amount type.
- Causal effects of federal cyber strategies; the data is observational.
- A complete researcher census; name ambiguity and low ORCID coverage remain.

## 12. Reproduce

```powershell
python main.py analysis
```

This writes the report and the CSV tables under `reports/analysis/`. Raw source
files and the SQLite database are not committed; rebuild them with
`python main.py full` (funding collectors) and `python main.py discovery`
(discovery-only sources).
"""
        report_path.parent.mkdir(parents=True, exist_ok=True)
        report_path.write_text(report, encoding="utf-8")
        written.insert(0, report_path)
        return written

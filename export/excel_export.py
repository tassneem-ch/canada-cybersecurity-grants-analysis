"""Ten-sheet Excel workbook export."""
from __future__ import annotations

import json
import logging
from datetime import datetime
from pathlib import Path

import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from sqlalchemy import func, select

from analysis.summary import Analyzer
from core.config import paths
from database.models import (
    Award,
    CollectionRun,
    Project,
    Researcher,
    Source,
)
from database.repository import Repository

log = logging.getLogger("ccrf.export")

HEADER_FILL = PatternFill("solid", fgColor="1F3864")
HEADER_FONT = Font(color="FFFFFF", bold=True)
TITLE_FONT = Font(bold=True, size=12)

DATA_DICTIONARY = [
    ("Projects", "Project_ID", "string", "Stable internal identifier (SHA-1 based)."),
    ("Projects", "Title", "string", "Best available project title, in the language published by the funder."),
    ("Projects", "Title_EN / Title_FR", "string", "English and French titles when the source publishes both; otherwise blank, never machine translated."),
    ("Projects", "Source_ID", "string", "Collector/source that supplied the surviving project record. A deduplicated project may carry awards from other funders; see the Awards sheet for the original source of each amount."),
    ("Projects", "Institution", "string", "Host or recipient institution linked to the project."),
    ("Projects", "PI", "string", "Principal investigator where the funder publishes one."),
    ("Projects", "Main_Category", "string", "Primary cybersecurity category from the 24-category bilingual taxonomy."),
    ("Projects", "Secondary_Categories", "string", "Additional categories above the scoring threshold, semicolon separated."),
    ("Projects", "Relevance_Score", "number", "Weighted keyword score; higher means stronger cybersecurity evidence."),
    ("Projects", "Classification_Method", "string", "keyword_exact, semantic, or source_program for dedicated cybersecurity programs."),
    ("Projects", "Amount_CAD", "number", "Sum of the preferred award records (totals preferred over annual payments). Blank with no award means undisclosed, not zero."),
    ("Projects", "Fiscal_Years", "string", "Fiscal years represented by the linked award records."),
    ("Projects", "Grant_IDs", "string", "Funder grant/application identifiers, semicolon separated."),
    ("Projects", "Verification_Level", "string", "A = official first-party record; B = derived/incomplete field; C = third-party unverified."),
    ("Awards", "Award_ID", "string", "Stable award identifier; several components per grant are preserved."),
    ("Awards", "Amount", "number", "Amount exactly as published, in the original currency."),
    ("Awards", "Amount_CAD", "number", "CAD amount when a conversion is available; otherwise blank."),
    ("Awards", "Amount_Type", "string", "total, total_awarded, committed, payment, paid_fiscal_year, expenditure or research_amount. Do not sum different types together."),
    ("Awards", "Component_Key", "string", "Source-specific component label, for example the NSERC installment. Distinguishes several components of the same grant and year."),
    ("Awards", "Award_Year", "integer", "Competition or award year as published."),
    ("Awards", "Fiscal_Year", "integer", "Fiscal year of the payment/commitment (ending year)."),
    ("Awards", "Grant_Identifier", "string", "Funder grant, file, application or dossier number."),
    ("Researchers", "Researcher_ID", "string", "Stable internal researcher identifier."),
    ("Researchers", "ORCID", "string", "ORCID iD where available; blank otherwise."),
    ("Researchers", "Projects", "integer", "Number of linked projects."),
    ("Institutions", "Amount_CAD", "number", "Award amount attributed to the institution; split evenly when a project has several institutions."),
    ("Partnerships", "Contribution_Status", "string", "disclosed, not_disclosed, or unknown. Undisclosed is not zero."),
    ("Funding_Summary", "Amount_CAD", "number", "Preferred-award totals by agency and fiscal year."),
    ("Sources", "Status", "string", "integrated, partial, blocked or planned, as recorded in config/sources.json."),
    ("Collection_Coverage", "Projects / Award_Records", "integer", "Rows actually persisted for the source."),
    ("Unverified_Records", "Reason", "string", "Why the record is outside the definitive Level A ranking."),
]


class ExcelExporter:
    def __init__(self, repo: Repository):
        self.repo = repo
        self.s = repo.s
        self.analyzer = Analyzer(repo)

    # ------------------------------------------------------------------
    def export(self, path: Path | None = None) -> Path:
        target = path or (paths()["exports"] / "Canadian_Cybersecurity_Research_Funding.xlsx")
        target.parent.mkdir(parents=True, exist_ok=True)
        sheets = {
            "Projects": self.analyzer.projects_view(),
            "Researchers": self.analyzer.top_researchers(limit=100000),
            "Awards": self.analyzer.awards_view(),
            "Institutions": self.analyzer.institutions_view(),
            "Partnerships": self.analyzer.partnerships_view(),
            "Funding_Summary": self._funding_summary(),
            "Sources": self._sources_view(),
            "Data_Dictionary": pd.DataFrame(DATA_DICTIONARY,
                                            columns=["Sheet", "Field", "Type", "Description"]),
            "Collection_Coverage": self._coverage_view(),
            "Unverified_Records": self._unverified_view(),
        }
        with pd.ExcelWriter(target, engine="openpyxl") as writer:
            for name, frame in sheets.items():
                frame.to_excel(writer, sheet_name=name, index=False)
                self._style(writer.sheets[name], frame, name)
        log.info("workbook written %s", target)
        return target

    # ------------------------------------------------------------------
    def _funding_summary(self) -> pd.DataFrame:
        by_year = self.analyzer.funding_by_year()
        by_agency = self.analyzer.funding_by_agency_year()
        by_category = self.analyzer.funding_by_category()
        frames = []
        if not by_year.empty:
            frame = by_year.copy()
            frame.insert(0, "Summary_Type", "All agencies by fiscal year")
            frames.append(frame)
        if not by_agency.empty:
            frame = by_agency.copy()
            frame.insert(0, "Summary_Type", "Agency by fiscal year")
            frames.append(frame)
        if not by_category.empty:
            frame = by_category.copy()
            frame.insert(0, "Summary_Type", "Cybersecurity category by agency")
            frames.append(frame)
        if not frames:
            return pd.DataFrame(columns=["Summary_Type", "Amount_CAD"])
        return pd.concat(frames, ignore_index=True, sort=False)

    # ------------------------------------------------------------------
    def _sources_view(self) -> pd.DataFrame:
        config_path = Path(__file__).resolve().parents[1] / "config" / "sources.json"
        config = json.loads(config_path.read_text(encoding="utf-8"))
        project_counts = dict(self.s.execute(
            select(Project.source_id, func.count()).group_by(Project.source_id)).all())
        award_counts = dict(self.s.execute(
            select(Award.source_id, func.count()).group_by(Award.source_id)).all())
        db_sources = {s.source_id: s for s in self.s.execute(select(Source)).scalars()}
        rows = []
        for group_code, group in config.items():
            for source in group.get("sources", []):
                source_id = source.get("id")
                db_source = db_sources.get(source_id)
                datasets = source.get("datasets") or []
                rows.append({
                    "Group": group_code,
                    "Group_Label": group.get("label"),
                    "Source_ID": source_id,
                    "Source": source.get("name"),
                    "Acronym": source.get("acronym"),
                    "Status": (db_source.status if db_source else None) or source.get("status"),
                    "Website": source.get("website"),
                    "Access_Method": source.get("access_method"),
                    "Collector": source.get("collector"),
                    "Evidence_Level": source.get("evidence_level"),
                    "Earliest_Year": source.get("earliest_year")
                    or min([d.get("earliest_year") for d in datasets if d.get("earliest_year")],
                           default=None),
                    "Latest_Year": source.get("latest_year")
                    or max([d.get("latest_year") for d in datasets if d.get("latest_year")],
                           default=None),
                    "Projects": project_counts.get(source_id, 0),
                    "Award_Records": award_counts.get(source_id, 0),
                    "Datasets": " | ".join(d.get("name", "") for d in datasets),
                    "Dataset_URLs": " | ".join(d.get("url", "") for d in datasets),
                    "Limitations": source.get("limitations"),
                })
        return pd.DataFrame(rows).sort_values(["Group", "Source_ID"])

    # ------------------------------------------------------------------
    def _coverage_view(self) -> pd.DataFrame:
        coverage = self.analyzer.coverage()
        runs = self.s.execute(
            select(CollectionRun).order_by(CollectionRun.started_at.desc())).scalars()
        latest: dict[str, CollectionRun] = {}
        for run in runs:
            latest.setdefault(run.source_id, run)
        if coverage.empty:
            return coverage
        coverage = coverage.copy()
        coverage["Last_Run_Status"] = coverage["Source_ID"].map(
            lambda sid: latest[sid].status if sid in latest else None)
        coverage["Last_Run_At"] = coverage["Source_ID"].map(
            lambda sid: latest[sid].finished_at or latest[sid].started_at if sid in latest else None)
        coverage["Last_Run_Records_Kept"] = coverage["Source_ID"].map(
            lambda sid: latest[sid].records_kept if sid in latest else None)
        coverage["Last_Run_Message"] = coverage["Source_ID"].map(
            lambda sid: (latest[sid].message or latest[sid].error) if sid in latest else None)
        return coverage

    # ------------------------------------------------------------------
    def _unverified_view(self) -> pd.DataFrame:
        rows = []
        projects = self.s.execute(
            select(Project).where(Project.verification_level != "A")).scalars()
        for project in projects:
            rows.append({
                "Entity_Type": "project",
                "Entity_ID": project.project_id,
                "Title_or_Name": project.title,
                "Source_ID": project.source_id,
                "Verification_Level": project.verification_level,
                "Reason": project.notes or "Derived or incomplete first-party record",
                "Amount_CAD": None,
                "Fiscal_Year": None,
            })
        awards = self.s.execute(
            select(Award, Project.title).outerjoin(Project, Award.project_id == Project.project_id)
            .where(Award.evidence_level != "A")).all()
        for award, title in awards:
            rows.append({
                "Entity_Type": "award",
                "Entity_ID": award.award_id,
                "Title_or_Name": title,
                "Source_ID": award.agency_source_id,
                "Verification_Level": award.evidence_level,
                "Reason": award.award_status or "Third-party or unverified award record",
                "Amount_CAD": (float(award.amount_cad) if award.amount_cad is not None
                               else (float(award.amount) if award.amount is not None else None)),
                "Fiscal_Year": award.fiscal_year or award.award_year,
            })
        return pd.DataFrame(rows, columns=["Entity_Type", "Entity_ID", "Title_or_Name",
                                           "Source_ID", "Verification_Level", "Reason",
                                           "Amount_CAD", "Fiscal_Year"])

    # ------------------------------------------------------------------
    @staticmethod
    def _style(worksheet, frame: pd.DataFrame, name: str) -> None:
        worksheet.freeze_panes = "A2"
        worksheet.auto_filter.ref = worksheet.dimensions
        for idx, column in enumerate(frame.columns, start=1):
            cell = worksheet.cell(row=1, column=idx)
            cell.fill = HEADER_FILL
            cell.font = HEADER_FONT
            cell.alignment = Alignment(vertical="center", wrap_text=True)
            width = max(10, min(60, len(str(column)) + 4))
            sample = frame[column].head(50).astype(str)
            if not sample.empty:
                longest = sample.str.len().max()
                if pd.notna(longest):
                    width = max(width, min(60, int(longest) + 2))
            worksheet.column_dimensions[get_column_letter(idx)].width = width
            if name in {"Projects", "Sources", "Collection_Coverage", "Unverified_Records"}:
                for row in range(2, min(worksheet.max_row, 2000) + 1):
                    worksheet.cell(row=row, column=idx).alignment = Alignment(
                        vertical="top", wrap_text=column in {"Title", "Notes", "Limitations",
                                                             "Datasets", "Reason", "Title_or_Name"})
        worksheet.row_dimensions[1].height = 30

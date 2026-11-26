"""Standalone source inventory workbook.

The inventory is deliberately separate from the 10-sheet research-funding
workbook: it documents every organisation in the registry, including those that
could not be integrated, so coverage gaps are auditable.
"""
from __future__ import annotations

import json
from datetime import datetime
from pathlib import Path

import pandas as pd
from openpyxl.styles import Alignment, Font, PatternFill
from openpyxl.utils import get_column_letter
from sqlalchemy import func, select

from core.config import PROJECT_ROOT, paths
from database.models import Award, Project
from database.repository import Repository

HEADER_FILL = PatternFill("solid", fgColor="1F3864")
HEADER_FONT = Font(color="FFFFFF", bold=True)


class SourceInventory:
    def __init__(self, repo: Repository):
        self.repo = repo
        self.s = repo.s
        self.config = json.loads(
            (PROJECT_ROOT / "config" / "sources.json").read_text(encoding="utf-8"))

    def export(self, path: Path | None = None) -> Path:
        target = path or (paths()["exports"] / "SOURCE_INVENTORY.xlsx")
        target.parent.mkdir(parents=True, exist_ok=True)
        projects = dict(self.s.execute(
            select(Project.source_id, func.count()).group_by(Project.source_id)).all())
        awards = dict(self.s.execute(
            select(Award.source_id, func.count()).group_by(Award.source_id)).all())

        rows, dataset_rows, limitation_rows, group_rows = [], [], [], []
        for group_code, group in self.config.items():
            sources = group.get("sources", [])
            integrated = sum(1 for s in sources if s.get("status") == "integrated")
            group_rows.append({
                "Group": group_code,
                "Label": group.get("label"),
                "Organisations": len(sources),
                "Integrated": integrated,
                "Partial_or_Blocked": len(sources) - integrated,
            })
            for source in sources:
                sid = source.get("id")
                datasets = source.get("datasets") or []
                years = [d.get("earliest_year") for d in datasets if d.get("earliest_year")]
                latest = [d.get("latest_year") for d in datasets if d.get("latest_year")]
                row = {
                    "Group": group_code,
                    "Group_Label": group.get("label"),
                    "Source_ID": sid,
                    "Source": source.get("name"),
                    "Name_FR": source.get("name_fr"),
                    "Acronym": source.get("acronym"),
                    "Website": source.get("website"),
                    "Status": source.get("status"),
                    "Access_Method": source.get("access_method"),
                    "Collector": source.get("collector"),
                    "Evidence_Level": source.get("evidence_level"),
                    "Earliest_Year": source.get("earliest_year") or (min(years) if years else None),
                    "Latest_Year": source.get("latest_year") or (max(latest) if latest else None),
                    "Projects": projects.get(sid, 0),
                    "Award_Records": awards.get(sid, 0),
                    "Historical_Coverage": source.get("historical_coverage"),
                    "Limitations": source.get("limitations"),
                }
                rows.append(row)
                for dataset in datasets:
                    dataset_rows.append({
                        "Source_ID": sid,
                        "Source": source.get("name"),
                        "Dataset": dataset.get("name"),
                        "Format": dataset.get("format"),
                        "URL": dataset.get("url"),
                        "Earliest_Year": dataset.get("earliest_year"),
                        "Latest_Year": dataset.get("latest_year"),
                    })
                if source.get("status") != "integrated" or source.get("limitations"):
                    limitation_rows.append({
                        "Group": group_code,
                        "Source_ID": sid,
                        "Source": source.get("name"),
                        "Status": source.get("status"),
                        "Limitations": source.get("limitations"),
                        "Projects": projects.get(sid, 0),
                        "Award_Records": awards.get(sid, 0),
                    })

        frames = {
            "Groups": pd.DataFrame(group_rows),
            "Source_Inventory": pd.DataFrame(rows).sort_values(["Group", "Source_ID"]),
            "Datasets": (pd.DataFrame(dataset_rows).sort_values(["Source_ID", "Earliest_Year"])
                         if dataset_rows else pd.DataFrame(
                             columns=["Source_ID", "Source", "Dataset", "Format", "URL",
                                      "Earliest_Year", "Latest_Year"])),
            "Coverage_Limitations": (pd.DataFrame(limitation_rows).sort_values(
                ["Group", "Source_ID"]) if limitation_rows else pd.DataFrame(
                    columns=["Group", "Source_ID", "Source", "Status", "Limitations",
                             "Projects", "Award_Records"])),
            "Read_Me": pd.DataFrame([
                ["Generated", f"{datetime.utcnow():%Y-%m-%d %H:%M} UTC"],
                ["Scope", "All organisations listed in config/sources.json, groups A-F and ACADEMIC."],
                ["Status meaning",
                 "integrated = a working collector persisted records; partial = reachable but no "
                 "award-level dataset or only discovery data; blocked = access refused."],
                ["Undisclosed amounts", "Blank, never zero. No values are imputed or estimated."],
                ["Level A records", "Official first-party funder data; only these feed definitive rankings."],
                ["Level B records", "First-party data with a derived or incomplete field (for example FRQ labels)."],
                ["Level C records", "Third-party discovery/enrichment data, never used as funding evidence."],
            ], columns=["Item", "Detail"]),
        }
        with pd.ExcelWriter(target, engine="openpyxl") as writer:
            for name, frame in frames.items():
                frame.to_excel(writer, sheet_name=name, index=False)
                self._style(writer.sheets[name], frame)
        return target

    @staticmethod
    def _style(worksheet, frame: pd.DataFrame) -> None:
        worksheet.freeze_panes = "A2"
        worksheet.auto_filter.ref = worksheet.dimensions
        for idx, column in enumerate(frame.columns, start=1):
            cell = worksheet.cell(row=1, column=idx)
            cell.fill = HEADER_FILL
            cell.font = HEADER_FONT
            cell.alignment = Alignment(vertical="center", wrap_text=True)
            width = max(12, min(60, len(str(column)) + 4))
            sample = frame[column].head(60).astype(str)
            if not sample.empty:
                longest = sample.str.len().max()
                if pd.notna(longest):
                    width = max(width, min(60, int(longest) + 2))
            worksheet.column_dimensions[get_column_letter(idx)].width = width
        worksheet.row_dimensions[1].height = 28

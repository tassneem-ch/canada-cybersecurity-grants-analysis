"""Markdown report generation for collection, quality and scraper status."""
from __future__ import annotations

import importlib.util
import json
from collections import Counter
from datetime import datetime
from pathlib import Path

from sqlalchemy import func, select

from analysis.summary import Analyzer
from core.config import paths
from database.models import (
    Award,
    CollectionRun,
    DedupMatch,
    Project,
    ProjectClassification,
    ReviewQueue,
    Source,
)
from database.repository import Repository


def _table(headers: list[str], rows: list[list]) -> str:
    lines = ["| " + " | ".join(headers) + " |",
             "|" + "|".join(["---"] * len(headers)) + "|"]
    for row in rows:
        lines.append("| " + " | ".join("" if cell is None else str(cell) for cell in row) + " |")
    return "\n".join(lines)


class ReportGenerator:
    def __init__(self, repo: Repository):
        self.repo = repo
        self.s = repo.s
        self.analyzer = Analyzer(repo)
        self.out_dir = paths()["reports"]
        self.out_dir.mkdir(parents=True, exist_ok=True)

    def generate(self) -> list[Path]:
        return [self.collection_report(), self.quality_report(), self.scraper_status_report()]

    # ------------------------------------------------------------------
    def collection_report(self) -> Path:
        coverage = self.analyzer.coverage()
        config = json.loads((Path(__file__).resolve().parents[1] / "config" / "sources.json")
                            .read_text(encoding="utf-8"))
        rows = []
        for group_code, group in config.items():
            for source in group.get("sources", []):
                match = coverage[coverage["Source_ID"] == source["id"]] if not coverage.empty else None
                projects = int(match.iloc[0]["Projects"]) if match is not None and not match.empty else 0
                amount = float(match.iloc[0]["Amount_CAD"]) if match is not None and not match.empty else 0.0
                rows.append([group_code, source.get("acronym") or source.get("name"),
                             source.get("status"), projects, f"{amount:,.0f}",
                             source.get("limitations") or ""])
        lines = [
            "# Collection Report",
            "",
            f"Generated: {datetime.utcnow():%Y-%m-%d %H:%M} UTC",
            "",
            "Coverage is reported for every source in `config/sources.json`, including sources that",
            "could not be integrated. A source is only marked *integrated* when records were persisted.",
            "",
            _table(["Group", "Source", "Status", "Projects", "Amount (CAD)", "Limitations"], rows),
            "",
            "## Notes",
            "",
            "- Amounts are preferred-award totals (committed/total award values where published,",
            "  otherwise annual payments). Different amount types are never summed together.",
            "- `partial` means the source is reachable but coverage is incomplete (blocked dashboard,",
            "  missing historical files, or only aggregate disclosure).",
            "- Undisclosed amounts are blank, never zero.",
        ]
        path = self.out_dir / "COLLECTION_REPORT.md"
        path.write_text("\n".join(lines), encoding="utf-8")
        return path

    # ------------------------------------------------------------------
    def quality_report(self) -> Path:
        total_projects = self.s.scalar(select(func.count()).select_from(Project)) or 0
        total_awards = self.s.scalar(select(func.count()).select_from(Award)) or 0
        levels = dict(self.s.execute(
            select(Project.verification_level, func.count()).group_by(Project.verification_level)).all())
        missing_amount = self.s.scalar(
            select(func.count()).select_from(Project).where(
                ~Project.project_id.in_(select(Award.project_id).where(Award.project_id.is_not(None)))))
        categories = self.s.execute(
            select(ProjectClassification.main_category, func.count())
            .group_by(ProjectClassification.main_category)
            .order_by(func.count().desc())).all()
        review = self.s.execute(
            select(ReviewQueue.entity_type, func.count()).group_by(ReviewQueue.entity_type)).all()
        dedup = self.s.execute(
            select(DedupMatch.decision, func.count()).group_by(DedupMatch.decision)).all()
        years = self.s.execute(
            select(func.min(Award.fiscal_year), func.max(Award.fiscal_year))).one()

        lines = [
            "# Data Quality Report",
            "",
            f"Generated: {datetime.utcnow():%Y-%m-%d %H:%M} UTC",
            "",
            "## Totals",
            "",
            _table(["Metric", "Value"], [
                ["Projects", total_projects],
                ["Award records", total_awards],
                ["Projects without any award amount", missing_amount],
                ["Fiscal year range", f"{years[0]}–{years[1]}"],
            ]),
            "",
            "## Verification levels",
            "",
            _table(["Level", "Projects"], [[k or "(blank)", v] for k, v in sorted(levels.items())]),
            "",
            "Level A records alone are used in definitive rankings; B/C records are exported in the",
            "`Unverified_Records` sheet.",
            "",
            "## Cybersecurity categories",
            "",
            _table(["Category", "Projects"], categories),
            "",
            "## Review queue",
            "",
            _table(["Entity", "Open items"], review) if review else "No open review items.",
            "",
            "## Deduplication",
            "",
            _table(["Decision", "Pairs"], dedup) if dedup else "Deduplication has not produced candidate pairs.",
            "",
            "## Known limitations",
            "",
            "- FRQ publishes no project titles; labels are derived from program and research-object",
            "  fields and flagged as Level B.",
            "- CIHR publishes both paid and total-awarded columns; NSERC and SSHRC publish annual",
            "  expenditures. The export prefers totals and never adds the two.",
            "- CFI’s dashboard is behind Cloudflare and returns HTTP 403; no CFI awards were collected.",
            "- NRC and some provincial/industry sources publish only proactive-disclosure or",
            "  aggregate information and are recorded as partial.",
        ]
        path = self.out_dir / "DATA_QUALITY_REPORT.md"
        path.write_text("\n".join(lines), encoding="utf-8")
        return path

    # ------------------------------------------------------------------
    @staticmethod
    def _collector_implemented(collector: str | None) -> str:
        """Whether the configured collector module actually exists."""
        if not collector:
            return "no"
        module = collector.split(":")[0].strip()
        try:
            return "yes" if importlib.util.find_spec(module) else "no"
        except (ImportError, ModuleNotFoundError, ValueError):
            return "no"

    def scraper_status_report(self) -> Path:
        sources = list(self.s.execute(select(Source)).scalars())
        latest: dict[str, CollectionRun] = {}
        for run in self.s.execute(select(CollectionRun).order_by(CollectionRun.started_at.desc())).scalars():
            latest.setdefault(run.source_id, run)
        rows = []
        for source in sources:
            run = latest.get(source.source_id)
            if run:
                raw = run.error or run.message or ""
                # Many collectors store their structured counters as the message;
                # show the registry limitation instead of a Python dict.
                if raw.startswith("{") and source.limitations:
                    reason = source.limitations
                else:
                    reason = raw or (source.limitations or "")
            else:
                reason = (
                    "No collector has been run for this source. "
                    + (source.limitations or "")
                )
            rows.append([
                source.group_code, source.acronym or source.name, source.status,
                source.collector or "—",
                self._collector_implemented(source.collector),
                run.status if run else "not run",
                run.records_kept if run else 0,
                reason[:240],
            ])
        lines = [
            "# Scraper Status Report",
            "",
            f"Generated: {datetime.utcnow():%Y-%m-%d %H:%M} UTC",
            "",
            _table(["Group", "Source", "Registry status", "Collector", "Implemented",
                    "Last run", "Records kept", "Why / last message"], rows),
            "",
            "**How to read this report**",
            "",
            "- `integrated` sources have a funding collector that persists award-level records.",
            "- `partial` sources are collected for discovery/context only, or are blocked. "
            "Discovery collectors never create awards and never contribute to funding totals.",
            "- `Implemented = yes` means the configured collector module exists; `no` means "
            "the source is documented but has no collector.",
            "- `not run` means no collection attempt has been recorded yet. The *Why* column "
            "gives the registry limitation for those sources.",
            "- `blocked` means access was actively refused (HTTP 403, robots.txt or a CAPTCHA).",
            "",
            "Runs are incremental and resumable: every processed asset is recorded in `ingest_state`",
            "with its SHA-256 hash, so re-running a collector skips unchanged files.",
        ]
        path = self.out_dir / "SCRAPER_STATUS_REPORT.md"
        path.write_text("\n".join(lines), encoding="utf-8")
        return path

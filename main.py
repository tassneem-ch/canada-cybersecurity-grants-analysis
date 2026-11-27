"""Command line entry point for the Canadian cybersecurity research funding database.

Usage examples::

    python main.py full
    python main.py incremental --years 2024 2025
    python main.py single-source --source cihr --years 2023
    python main.py discovery
    python main.py gc-bulk
    python main.py classify
    python main.py validate
    python main.py dedup
    python main.py export
    python main.py report
    python main.py analysis
"""
from __future__ import annotations

import argparse
import logging
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))

from analysis.narrative import AnalysisReport
from analysis.reports import ReportGenerator
from analysis.summary import Analyzer
from core.logging_setup import setup_logging
from database.connection import init_db, session_scope
from database.repository import Repository
from export.excel_export import ExcelExporter
from export.source_inventory import SourceInventory
from processing.classification import get_classifier
from processing.dedup import Deduplicator
from processing.validation import Validator
from scrapers.cihr_scraper import CIHRScraper
from scrapers.csin_scraper import CSINScraper
from scrapers.discovery import (
    CentreScraper,
    CrossrefCollector,
    IndustryDiscoveryScraper,
    OpenAlexCollector,
    ORCIDCollector,
    ProbeScraper,
    UniversityScraper,
    discovery_source_ids,
)
from scrapers.frq_scraper import FRQScraper
from scrapers.government_scraper import GCGrantsScraper
from scrapers.ncc_scraper import NCCScraper
from scrapers.nserc_scraper import NSERCScraper
from scrapers.sshrc_scraper import SSHRCScraper

log = logging.getLogger("ccrf.cli")

def _probe(source_id: str):
    """Build a collector that only checks availability and records a limitation."""
    return lambda mode="full", options=None: ProbeScraper(
        source_id, mode=mode, options=options)


COLLECTORS = {
    # Funding collectors
    "nserc": NSERCScraper,
    "sshrc": SSHRCScraper,
    "cihr": CIHRScraper,
    "frq": FRQScraper,
    "ncc": NCCScraper,
    "csin": CSINScraper,
    "gc_grants": GCGrantsScraper,
    # Discovery-only: no award-level dataset is published.
    "cfi": _probe("cfi"),
    "nrc": _probe("nrc"),
    "ontario_centre_innovation": _probe("ontario_centre_innovation"),
    "alberta_innovates": _probe("alberta_innovates"),
    "innovate_bc": _probe("innovate_bc"),
    "saskatchewan_innovation": _probe("saskatchewan_innovation"),
    "research_manitoba": _probe("research_manitoba"),
    "research_nova_scotia": _probe("research_nova_scotia"),
    "nbif": _probe("nbif"),
    "yukon_research": _probe("yukon_research"),
    "nwt_research": _probe("nwt_research"),
    "nunavut_research": _probe("nunavut_research"),
    "cccs": _probe("cccs"),
    "cse": _probe("cse"),
    "ised": _probe("ised"),
    "public_safety": _probe("public_safety"),
    "drdc": _probe("drdc"),
    "provincial_governments": _probe("provincial_governments"),
    "cisco": _probe("cisco"),
    "ibm": _probe("ibm"),
    "fortinet": _probe("fortinet"),
    "telus": _probe("telus"),
    "bell": _probe("bell"),
    "rogers_cybersecure_catalyst": _probe("rogers_cybersecure_catalyst"),
    # Discovery-only: research centres and partner inventories.
    "university_registry": UniversityScraper,
    "unb_cic": lambda **kw: CentreScraper("unb_cic", **kw),
    "uwaterloo_cpi": lambda **kw: CentreScraper("uwaterloo_cpi", **kw),
    "industry_discovery": IndustryDiscoveryScraper,
    # Discovery-only: publication metadata used to enrich known researchers.
    "openalex": OpenAlexCollector,
    "orcid": ORCIDCollector,
    "crossref": CrossrefCollector,
}

DEFAULT_ORDER = ["nserc", "sshrc", "cihr", "frq", "ncc", "csin", "gc_grants"]


def _options(args) -> dict:
    options: dict = {}
    if getattr(args, "years", None):
        options["years"] = args.years
    if getattr(args, "refresh", False):
        options["refresh"] = True
    if getattr(args, "workers", None):
        options["workers"] = args.workers
    if getattr(args, "max_years", None):
        options["max_years"] = args.max_years
    if getattr(args, "max_rows", None):
        options["max_rows"] = args.max_rows
    return options


def _run(source_id: str, mode: str, options: dict) -> dict:
    collector = COLLECTORS[source_id](mode=mode, options=options)
    log.info("=== %s (%s) ===", source_id, mode)
    return collector.run()


def cmd_full(args) -> int:
    init_db()
    results = {}
    for source_id in DEFAULT_ORDER:
        results[source_id] = _run(source_id, "full", _options(args))
    _print_results(results)
    return 0 if all(r.get("status") in {"success", "partial"} for r in results.values()) else 1


def cmd_incremental(args) -> int:
    init_db()
    results = {}
    for source_id in DEFAULT_ORDER:
        results[source_id] = _run(source_id, "incremental", _options(args))
    _print_results(results)
    return 0


def cmd_single(args) -> int:
    init_db()
    if args.source not in COLLECTORS:
        log.error("Unknown or not-yet-implemented source %r. Available: %s",
                  args.source, ", ".join(sorted(COLLECTORS)))
        return 2
    result = _run(args.source, args.mode, _options(args))
    _print_results({args.source: result})
    return 0 if result.get("status") in {"success", "partial"} else 1


def cmd_discovery(args) -> int:
    """Run every discovery-only source (no award records are created)."""
    init_db()
    results: dict[str, dict] = {}
    for source_id in discovery_source_ids():
        try:
            results[source_id] = _run(source_id, args.mode, _options(args))
        except Exception as exc:  # noqa: BLE001
            log.error("Discovery collector %s failed: %s", source_id, exc)
            results[source_id] = {"status": "error", "error": str(exc)}
    _print_results(results)
    return 0


def cmd_classify(args) -> int:
    init_db()
    classifier = get_classifier()
    changed = 0
    with session_scope() as session:
        repo = Repository(session)
        from sqlalchemy import select

        from database.models import Project, ProjectClassification
        projects = list(session.execute(select(Project)).scalars())
        existing = {
            row.project_id: row
            for row in session.execute(select(ProjectClassification)).scalars()
        }
        for project in projects:
            prior = existing.get(project.project_id)
            # Preserve keywords that were supplied by the source but are not
            # stored on the project itself (for example FRQ's Mots_cles).
            prior_terms = " ".join(prior.matched_keywords or []) if prior else ""
            extra = " ".join(filter(None, (project.main_research_area, prior_terms)))
            result = classifier.classify(project.title, project.abstract or project.description,
                                         extra=extra)
            if project.source_id == "ncc" and not result.is_relevant:
                result.is_relevant = True
                result.method = f"{result.method}+source_program"
                result.verification_status = "source_verified"
                result.main_category = result.main_category or "emerging"
            repo.upsert_classification(project.project_id, result)
            changed += 1
        print(f"Reclassified {changed} projects")
    return 0


def cmd_validate(args) -> int:
    init_db()
    with session_scope() as session:
        report = Validator(Repository(session)).run()
        print("VALIDATION", report)
    return 0


def cmd_dedup(args) -> int:
    init_db()
    with session_scope() as session:
        stats = Deduplicator(Repository(session)).run()
        print("DEDUP", stats)
    return 0


def cmd_export(args) -> int:
    init_db()
    with session_scope() as session:
        path = ExcelExporter(Repository(session)).export(
            Path(args.output) if args.output else None)
        print("EXPORTED", path)
    return 0


def cmd_report(args) -> int:
    init_db()
    with session_scope() as session:
        paths = ReportGenerator(Repository(session)).generate()
        for path in paths:
            print("REPORT", path)
    return 0


def cmd_gc_bulk(args) -> int:
    """Stream the full federal grants CSV (complete coverage, ~2.4 GB)."""
    init_db()
    result = _run("gc_grants", "bulk", _options(args))
    _print_results({"gc_grants": result})
    return 0 if result.get("status") in {"success", "partial"} else 1


def cmd_inventory(args) -> int:
    init_db()
    with session_scope() as session:
        path = SourceInventory(Repository(session)).export(
            Path(args.output) if args.output else None)
        print("INVENTORY", path)
    return 0


def cmd_analysis(args) -> int:
    init_db()
    with session_scope() as session:
        paths = AnalysisReport(Repository(session)).generate(
            Path(args.output_dir) if args.output_dir else None,
            Path(args.report) if args.report else None,
        )
        for path in paths:
            print("ANALYSIS", path)
    return 0


def cmd_status(args) -> int:
    init_db()
    with session_scope() as session:
        repo = Repository(session)
        print("COUNTS", repo.counts())
        analyzer = Analyzer(repo)
        coverage = analyzer.coverage()
        if not coverage.empty:
            print(coverage[["Group", "Source_ID", "Status", "Projects", "Award_Records",
                            "Amount_CAD"]].to_string(index=False))
    return 0


def _print_results(results: dict) -> None:
    for source_id, result in results.items():
        print(f"{source_id}: status={result.get('status')} kept={result.get('kept')} "
              f"failed={result.get('failed')} message={result.get('error') or result.get('message')}")


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__)
    sub = parser.add_subparsers(dest="command", required=True)

    def add_common(p):
        p.add_argument("--years", nargs="*", type=int,
                       help="Fiscal years to collect (default: all available).")
        p.add_argument("--refresh", action="store_true",
                       help="Re-download source files even when cached.")
        p.add_argument("--workers", type=int, default=None,
                       help="Parallel download workers.")
        p.add_argument("--max-years", type=int, default=None,
                       help="Only process the most recent N years.")
        p.add_argument("--max-rows", type=int, default=None,
                       help="Limit rows for smoke tests (bulk collectors).")

    p = sub.add_parser("full", help="Run every funding collector over all available years.")
    add_common(p)
    p.set_defaults(func=cmd_full)

    p = sub.add_parser("incremental", help="Re-check sources and ingest new or changed assets.")
    add_common(p)
    p.set_defaults(func=cmd_incremental)

    p = sub.add_parser("single-source", help="Run one collector.")
    p.add_argument("--source", required=True, choices=sorted(COLLECTORS))
    p.add_argument("--mode", default="full", choices=["full", "incremental", "bulk"])
    add_common(p)
    p.set_defaults(func=cmd_single)

    p = sub.add_parser(
        "gc-bulk",
        help="Stream the full 2.4 GB federal grants CSV and load cyber agreements.",
    )
    add_common(p)
    p.set_defaults(func=cmd_gc_bulk)

    p = sub.add_parser(
        "discovery",
        help="Run discovery-only collectors (no award records; documents limitations).",
    )
    p.add_argument("--mode", default="full", choices=["full", "incremental"])
    add_common(p)
    p.set_defaults(func=cmd_discovery)

    p = sub.add_parser("classify", help="Re-run the 24-category classifier on stored projects.")
    p.set_defaults(func=cmd_classify)

    p = sub.add_parser("validate", help="Grade records and enqueue quality issues.")
    p.set_defaults(func=cmd_validate)

    p = sub.add_parser("dedup", help="Detect and merge duplicate projects/researchers.")
    p.set_defaults(func=cmd_dedup)

    p = sub.add_parser("export", help="Write the 10-sheet Excel workbook.")
    p.add_argument("--output", default=None)
    p.set_defaults(func=cmd_export)

    p = sub.add_parser("report", help="Write collection, quality and scraper-status reports.")
    p.set_defaults(func=cmd_report)

    p = sub.add_parser("inventory", help="Write the standalone source-inventory workbook.")
    p.add_argument("--output", default=None)
    p.set_defaults(func=cmd_inventory)

    p = sub.add_parser(
        "analysis",
        help="Write reports/ANALYSIS_REPORT.md and the Phase 2 CSV tables.",
    )
    p.add_argument("--output-dir", default=None,
                   help="Directory for CSV tables (default: reports/analysis).")
    p.add_argument("--report", default=None,
                   help="Path for the Markdown report (default: reports/ANALYSIS_REPORT.md).")
    p.set_defaults(func=cmd_analysis)

    p = sub.add_parser("status", help="Print database counts and per-source coverage.")
    p.set_defaults(func=cmd_status)

    return parser


def main(argv: list[str] | None = None) -> int:
    setup_logging()
    args = build_parser().parse_args(argv)
    return args.func(args)


if __name__ == "__main__":
    raise SystemExit(main())

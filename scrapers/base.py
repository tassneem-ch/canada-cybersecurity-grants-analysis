"""Base collector class."""
from __future__ import annotations

import logging
import traceback
from datetime import datetime
from typing import Any

from core.config import get_source, paths, settings
from database.connection import session_scope
from database.repository import Repository
from scrapers.datasets import iter_csv_rows
from scrapers.http import BlockedError, HttpClient


class BaseScraper:
    source_id: str = ""

    def __init__(self, mode: str = "full", options: dict | None = None):
        self.mode = mode
        self.options = options or {}
        self.source = get_source(self.source_id) or {"id": self.source_id, "name": self.source_id}
        self.http = HttpClient()
        self.log = logging.getLogger(f"ccrf.{self.source_id}")
        self.stats: dict[str, Any] = {"seen": 0, "kept": 0, "failed": 0, "assets": 0}
        self.raw_dir = paths()["raw"] / self.source_id
        self.raw_dir.mkdir(parents=True, exist_ok=True)

    # ------------------------------------------------------------------
    def run(self) -> dict:
        with session_scope() as session:
            repo = Repository(session)
            repo.sync_sources()
            run_id = repo.start_run(self.source_id, self.mode)
            status, error = "success", None
            try:
                self.collect(repo)
                # Collectors that only probe availability or perform discovery
                # can report a more precise outcome than success/failed.
                status = self.stats.pop("status_override", None) or "success"
                if status == "success" and self.stats["failed"] and not self.stats["kept"]:
                    status = "failed"
                elif status == "success" and self.stats["failed"]:
                    status = "partial"
            except BlockedError as exc:
                status, error = "blocked", str(exc)
                self.log.error("Blocked: %s", exc)
            except Exception as exc:  # noqa: BLE001
                status, error = "error", f"{type(exc).__name__}: {exc}"
                self.log.error("Collector failed: %s\n%s", exc, traceback.format_exc())
            finally:
                repo.finish_run(run_id, status=status, stats=self.stats, error=error,
                                message=self.stats.get("message"))
                self.log.info("Run %s %s | %s", run_id, status, self.stats)
        self.stats["status"] = status
        self.stats["error"] = error
        return self.stats

    def collect(self, repo: Repository) -> None:
        raise NotImplementedError

    # ------------------------------------------------------------------
    def asset_path(self, filename: str) -> Any:
        safe = filename.replace("/", "_").replace("\\", "_")
        return self.raw_dir / safe

    def stream_rows(self, path, max_rows: int | None = None):
        return iter_csv_rows(path, max_rows=max_rows)

    def note_asset(self) -> None:
        self.stats["assets"] += 1

    def note_seen(self, n: int = 1) -> None:
        self.stats["seen"] += n

    def note_kept(self, n: int = 1) -> None:
        self.stats["kept"] += n

    def note_failed(self, n: int = 1) -> None:
        self.stats["failed"] += n

    def year_filter(self, years: list[int]) -> list[int]:
        selected = self.options.get("years")
        if selected:
            wanted = {int(y) for y in selected}
            return [y for y in years if y in wanted]
        limit = self.options.get("max_years")
        if limit:
            return years[-int(limit):]
        return years

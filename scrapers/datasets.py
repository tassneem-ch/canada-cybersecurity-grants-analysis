"""Reusable dataset/API access helpers for collectors."""
from __future__ import annotations

import csv
import hashlib
import io
import logging
import re
from concurrent.futures import ThreadPoolExecutor, as_completed
from datetime import datetime
from pathlib import Path
from typing import Iterable, Iterator

from core.config import paths

log = logging.getLogger("ccrf.datasets")

CKAN_BASE = "https://open.canada.ca/data/api/3/action"
DONNEES_QUEBEC_CKAN = "https://www.donneesquebec.ca/recherche/api/3/action"


def ckan_package(http, package_id: str, base: str = CKAN_BASE) -> dict:
    data = http.get_json(f"{base}/package_show", params={"id": package_id})
    return data["result"]


def ckan_search(http, query: str, rows: int = 20, base: str = CKAN_BASE) -> list[dict]:
    data = http.get_json(f"{base}/package_search", params={"q": query, "rows": rows})
    return data["result"]["results"]


def resource_url(resource: dict) -> str:
    url = resource.get("url", "")
    if url.startswith("/"):
        url = "https://open.canada.ca" + url
    return url


def choose_resources(package: dict) -> list[dict]:
    return package.get("resources", [])


def sniff_encoding(sample: bytes) -> str:
    for enc in ("utf-8-sig", "utf-8", "cp1252", "latin-1"):
        try:
            sample.decode(enc)
            return enc
        except UnicodeDecodeError:
            continue
    return "latin-1"


def iter_csv_rows(path: Path, *, encoding: str | None = None,
                  max_rows: int | None = None) -> Iterator[dict]:
    """Stream CSV rows with normalised header names. Memory-safe for multi-million row files."""
    with open(path, "rb") as fb:
        sample = fb.read(65536)
    enc = encoding or sniff_encoding(sample)
    with open(path, "r", encoding=enc, errors="replace", newline="") as fh:
        reader = csv.reader(fh)
        try:
            header = next(reader)
        except StopIteration:
            return
        header = [h.strip().lstrip("\ufeff") for h in header]
        for i, row in enumerate(reader):
            if max_rows is not None and i >= max_rows:
                break
            if len(row) < len(header):
                row = row + [""] * (len(header) - len(row))
            yield dict(zip(header, row))


def download_many(http, items: list[tuple[str, Path]], *, workers: int = 8,
                  force: bool = False, min_bytes: int = 100) -> list[dict]:
    """Download a list of (url, path) concurrently. Returns per-item result dicts."""
    results = []
    with ThreadPoolExecutor(max_workers=workers) as ex:
        futures = {
            ex.submit(_safe_download, http, url, path, force, min_bytes): (url, path)
            for url, path in items
        }
        for fut in as_completed(futures):
            url, path = futures[fut]
            try:
                p, digest, downloaded = fut.result()
                results.append({"url": url, "path": str(p), "sha256": digest,
                                "downloaded": downloaded, "ok": True})
                log.info("download ok %s (%s)", url.split("/")[-1], "new" if downloaded else "cached")
            except Exception as exc:  # noqa: BLE001
                log.error("download failed %s: %s", url, exc)
                results.append({"url": url, "path": str(path), "ok": False, "error": str(exc)})
    return results


def _safe_download(http, url: str, path: Path, force: bool, min_bytes: int):
    return http.download(url, path, force=force, expected_min_bytes=min_bytes)


def wayback_snapshot(http, url: str, *, prefer: str = "2024") -> str | None:
    """Return an id_ raw snapshot URL from the Internet Archive, or None."""
    cdx = "https://web.archive.org/cdx/search/cdx"
    try:
        data = http.get_json(cdx, params={
            "url": url, "output": "json", "filter": "statuscode:200",
            "limit": "5", "sort": "reverse",
        })
    except Exception as exc:  # noqa: BLE001
        log.warning("wayback CDX failed for %s: %s", url, exc)
        return None
    if not data or len(data) < 2:
        return None
    header, rows = data[0], data[1:]
    idx_ts = header.index("timestamp")
    idx_orig = header.index("original")
    for row in rows:
        ts, original = row[idx_ts], row[idx_orig]
        return f"https://web.archive.org/web/{ts}id_/{original}"
    return None


def text_fingerprint(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8", errors="replace")).hexdigest()

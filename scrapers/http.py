"""Polite HTTP client with robots.txt, per-domain rate limiting, caching and retries."""
from __future__ import annotations

import json
import logging
import random
import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from urllib.parse import urlencode, urlparse
from urllib.robotparser import RobotFileParser

import requests

from core.config import paths, settings
from core.utils import sha256_bytes, sha256_text

log = logging.getLogger("ccrf.http")


class BlockedError(RuntimeError):
    """A source actively refused access (403/Cloudflare/CAPTCHA)."""


class RobotsDisallowed(RuntimeError):
    pass


@dataclass
class CacheEntry:
    url: str
    fetched_at: float
    etag: str | None = None
    last_modified: str | None = None
    content_type: str | None = None
    status: int | None = None
    path: str | None = None


class HttpClient:
    def __init__(self, cache_dir: Path | None = None):
        cfg = settings()["http"]
        self.cfg = cfg
        self.cache_dir = cache_dir or (paths()["raw"] / "_cache")
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": cfg["user_agent"],
            "Accept-Language": "en-CA,en;q=0.9,fr-CA;q=0.8",
        })
        self._locks: dict[str, threading.Lock] = {}
        self._last_request: dict[str, float] = {}
        self._robots: dict[str, RobotFileParser | None] = {}
        self._crawl_delay: dict[str, float] = {}
        self._global_lock = threading.Lock()
        self._domain_semaphores: dict[str, threading.Semaphore] = {}

    # -- politeness ---------------------------------------------------
    def _domain_lock(self, domain: str) -> threading.Lock:
        with self._global_lock:
            return self._locks.setdefault(domain, threading.Lock())

    def _semaphore(self, domain: str) -> threading.Semaphore:
        with self._global_lock:
            conc = int(self.cfg.get("max_concurrency", 8))
            return self._domain_semaphores.setdefault(domain, threading.Semaphore(conc))

    def _delay(self, domain: str) -> float:
        base = float(self.cfg.get("per_domain_delay", {}).get(
            domain, self.cfg.get("default_delay_seconds", 1.0)))
        return max(base, self._crawl_delay.get(domain, 0.0))

    def _robots_allowed(self, url: str) -> bool:
        if not self.cfg.get("obey_robots_txt", True):
            return True
        parsed = urlparse(url)
        origin = f"{parsed.scheme}://{parsed.netloc}"
        rp = self._robots.get(origin, "__missing__")  # type: ignore[assignment]
        if rp == "__missing__":
            rp = RobotFileParser()
            rp.set_url(origin + "/robots.txt")
            try:
                resp = self.session.get(origin + "/robots.txt", timeout=20)
                if resp.status_code == 200:
                    rp.parse(resp.text.splitlines())
                    delay = rp.crawl_delay(self.cfg["user_agent"])
                    if delay:
                        # robots.txt Crawl-Delay is a per-host floor, not a hint.
                        self._crawl_delay[parsed.netloc] = float(delay)
                else:
                    rp = None
            except Exception:
                rp = None
            self._robots[origin] = rp
        if rp is None:
            return True
        return rp.can_fetch(self.cfg["user_agent"], url)

    def _wait_turn(self, domain: str) -> None:
        delay = self._delay(domain)
        with self._domain_lock(domain):
            last = self._last_request.get(domain, 0.0)
            elapsed = time.time() - last
            if elapsed < delay:
                time.sleep(delay - elapsed + random.uniform(0, 0.2))
            self._last_request[domain] = time.time()

    # -- core request -------------------------------------------------
    @staticmethod
    def _cache_url(url: str, params: dict | None = None) -> str:
        """Cache identity must include query parameters (CKAN uses ``?id=``)."""
        if not params:
            return url
        query = urlencode(sorted((k, v) for k, v in params.items() if v is not None))
        if not query:
            return url
        return url + ("&" if "?" in url else "?") + query

    def _cache_paths(self, url: str) -> tuple[Path, Path]:
        key = sha256_text(url)
        return self.cache_dir / f"{key}.bin", self.cache_dir / f"{key}.json"

    def _read_meta(self, url: str) -> CacheEntry | None:
        bin_path, meta_path = self._cache_paths(url)
        if not meta_path.exists() or not bin_path.exists():
            return None
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"))
            entry = CacheEntry(**meta)
            if entry.path and Path(entry.path).exists():
                return entry
        except Exception:
            return None
        return None

    def request(
        self,
        method: str,
        url: str,
        *,
        params: dict | None = None,
        headers: dict | None = None,
        timeout: int | None = None,
        allow_robots: bool = True,
        retries: int | None = None,
        stream: bool = False,
    ) -> requests.Response:
        if allow_robots and not self._robots_allowed(url):
            raise RobotsDisallowed(f"robots.txt disallows {url}")
        domain = urlparse(url).netloc
        retries = self.cfg["retries"] if retries is None else retries
        last_exc: Exception | None = None
        for attempt in range(retries + 1):
            self._wait_turn(domain)
            try:
                with self._semaphore(domain):
                    resp = self.session.request(
                        method, url, params=params, headers=headers,
                        timeout=timeout or self.cfg["timeout_seconds"],
                        allow_redirects=True, stream=stream,
                    )
                if resp.status_code == 429:
                    wait = float(resp.headers.get("Retry-After", 10))
                    log.warning("429 from %s; sleeping %.1fs", domain, wait)
                    time.sleep(min(wait, 60))
                    continue
                if resp.status_code in (500, 502, 503, 504):
                    raise requests.HTTPError(f"server error {resp.status_code}")
                if resp.status_code in (401, 403):
                    raise BlockedError(f"HTTP {resp.status_code} for {url}")
                return resp
            except BlockedError:
                raise
            except Exception as exc:  # noqa: BLE001
                last_exc = exc
                if attempt >= retries:
                    break
                backoff = self.cfg["backoff_seconds"] * (2 ** attempt) + random.uniform(0, 1)
                log.warning("Retry %d/%d for %s (%s); sleeping %.1fs", attempt + 1, retries, url, exc, backoff)
                time.sleep(backoff)
        raise RuntimeError(f"Request failed after {retries + 1} attempts: {url}: {last_exc}")

    def get_text(self, url: str, *, use_cache: bool = True, **kwargs) -> str:
        cache_url = self._cache_url(url, kwargs.get("params"))
        if use_cache:
            entry = self._read_meta(cache_url)
            if entry and time.time() - entry.fetched_at < self.cfg["cache_ttl_hours"] * 3600:
                return Path(entry.path).read_text(encoding="utf-8", errors="replace")
        headers = dict(kwargs.pop("headers", {}) or {})
        entry = self._read_meta(cache_url) if use_cache else None
        if entry:
            if entry.etag:
                headers["If-None-Match"] = entry.etag
            if entry.last_modified:
                headers["If-Modified-Since"] = entry.last_modified
        resp = self.request("GET", url, headers=headers, **kwargs)
        if resp.status_code == 304 and entry:
            entry.fetched_at = time.time()
            bin_path, meta_path = self._cache_paths(cache_url)
            meta_path.write_text(json.dumps(entry.__dict__), encoding="utf-8")
            return Path(entry.path).read_text(encoding="utf-8", errors="replace")
        resp.raise_for_status()
        text = resp.text
        self._store(cache_url, text.encode("utf-8"), resp)
        return text

    def get_json(self, url: str, *, use_cache: bool = True, **kwargs) -> dict | list:
        text = self.get_text(url, use_cache=use_cache, **kwargs)
        return json.loads(text)

    def _store(self, url: str, content: bytes, resp: requests.Response) -> CacheEntry:
        bin_path, meta_path = self._cache_paths(url)
        bin_path.write_bytes(content)
        entry = CacheEntry(
            url=url,
            fetched_at=time.time(),
            etag=resp.headers.get("ETag"),
            last_modified=resp.headers.get("Last-Modified"),
            content_type=resp.headers.get("Content-Type"),
            status=resp.status_code,
            path=str(bin_path),
        )
        meta_path.write_text(json.dumps(entry.__dict__), encoding="utf-8")
        return entry

    def download(self, url: str, dest: Path, *, force: bool = False, resume: bool = True,
                 expected_min_bytes: int = 0) -> tuple[Path, str, bool]:
        """Download to dest. Returns (path, sha256, downloaded?).

        Uses Range when a partial file exists. Content is validated against a minimum size.
        """
        dest.parent.mkdir(parents=True, exist_ok=True)
        meta_path = dest.with_suffix(dest.suffix + ".meta.json")
        if dest.exists() and not force:
            size = dest.stat().st_size
            meta = None
            if meta_path.exists():
                try:
                    meta = json.loads(meta_path.read_text(encoding="utf-8"))
                except Exception:  # noqa: BLE001
                    meta = None
            # A file without a completion marker is a partial download left by
            # an interrupted transfer.  Never treat it as cached: resume it.
            if size > expected_min_bytes and meta and int(meta.get("bytes", -1)) == size:
                data = dest.read_bytes()
                return dest, sha256_bytes(data), False
        headers = {}
        mode = "wb"
        existing = dest.stat().st_size if dest.exists() else 0
        if resume and existing > 0:
            headers["Range"] = f"bytes={existing}-"
            mode = "ab"
        resp = self.request("GET", url, headers=headers, stream=True, retries=self.cfg["retries"])
        if resp.status_code == 416:
            data = dest.read_bytes()
            return dest, sha256_bytes(data), False
        resp.raise_for_status()
        expected_total = None
        length = resp.headers.get("Content-Length")
        if resp.status_code == 206 and mode == "ab":
            if length and length.isdigit():
                expected_total = existing + int(length)
        elif resp.status_code == 200:
            if mode == "ab":
                mode = "wb"
                existing = 0
            if length and length.isdigit():
                expected_total = int(length)
        written = existing
        with open(dest, mode) as fh:
            for chunk in resp.iter_content(chunk_size=1 << 20):
                if chunk:
                    fh.write(chunk)
                    written += len(chunk)
        if written <= expected_min_bytes:
            raise RuntimeError(f"Downloaded file too small ({written} bytes): {url}")
        content_encoding = (resp.headers.get("Content-Encoding") or "identity").lower()
        if (expected_total is not None and content_encoding in {"", "identity"}
                and written != expected_total):
            raise RuntimeError(
                f"Incomplete download ({written} of {expected_total} bytes): {url}")
        data = dest.read_bytes()
        digest = sha256_bytes(data)
        meta = {
            "url": url, "sha256": digest, "bytes": written,
            "downloaded_at": __import__("datetime").datetime.utcnow().isoformat() + "Z",
            "content_type": resp.headers.get("Content-Type"),
            "etag": resp.headers.get("ETag"),
            "last_modified": resp.headers.get("Last-Modified"),
        }
        meta_path.write_text(json.dumps(meta, indent=2), encoding="utf-8")
        return dest, digest, True

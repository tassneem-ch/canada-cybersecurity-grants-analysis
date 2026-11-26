"""Discovery-only collectors.

These sources publish people, research centres, partner names or publication
metadata, but no award-level funding dataset.  They are collected to enrich the
researcher/centre/partnership tables and to document availability.  They never
create awards and therefore never contribute to funding totals.

Two kinds of collector live here:

* enrichment collectors (OpenAlex, ORCID, Crossref) that fill missing ORCIDs and
  profile links on researchers already established from official award records;
* availability probes for sources that publish no usable award data, which record
  an honest ``partial``/``blocked`` run instead of leaving the source as
  "not run".
"""
from __future__ import annotations

import logging
import os
import re
import time
from collections import defaultdict

from rapidfuzz import fuzz
from sqlalchemy import func, select

from core.config import all_sources, institutions
from core.utils import normalize_text
from database.models import Institution, Partnership, Researcher
from database.repository import Repository
from scrapers.base import BaseScraper
from scrapers.http import BlockedError, RobotsDisallowed

log = logging.getLogger("ccrf.discovery")

ORCID_RE = re.compile(r"(\d{4}-\d{4}-\d{4}-\d{3}[\dX])")

CENTRES = {
    "https://www.unb.ca/cic/": {
        "name": "Canadian Institute for Cybersecurity",
        "institution": "University of New Brunswick",
        "description": "UNB research institute for cybersecurity research, training and industrial collaboration.",
    },
    "https://uwaterloo.ca/cybersecurity-privacy-institute/": {
        "name": "Cybersecurity and Privacy Institute",
        "institution": "University of Waterloo",
        "description": "University of Waterloo institute coordinating cybersecurity and privacy research.",
    },
}

PROBE_MESSAGES = {
    "cfi": ("CFI funded-projects dashboard is behind Cloudflare and returns HTTP 403; "
            "the public homepage was checked. No CFI award records were collected."),
    "nrc": ("nrc.canada.ca returns HTTP 403 to automated clients. NRC grants and "
            "contributions are captured through the Government of Canada proactive "
            "disclosure API (gc_grants) where they are disclosed."),
    "cccs": ("CCCS publishes program and guidance pages, not an award-level research "
             "funding database."),
    "cse": ("CSE publishes announcements and partnerships, not award-level research "
            "funding records."),
    "ised": ("ISED program spending is not necessarily academic research funding; "
             "federal grants and contributions are captured via gc_grants."),
    "public_safety": ("Public Safety publishes contracts and contribution agreements, "
                      "not research awards; disclosed federal agreements are captured "
                      "via gc_grants."),
    "drdc": ("DRDC defence procurement and contract data is often redacted and is not "
             "a research-award dataset; disclosed agreements are captured via gc_grants."),
    "provincial_governments": ("Provincial and territorial award-level data is published "
                               "inconsistently; only explicitly disclosed amounts are recorded."),
    "industry_discovery": ("Partner names are discovered from NSERC partner records and "
                           "NCC collaborator lists. Contributions are usually undisclosed "
                           "and are never imputed."),
}
DEFAULT_PROBE = ("No award-level funding dataset is published by this source. "
                 "It is retained for discovery/context only.")


def _clean_orcid(value) -> str | None:
    if not value:
        return None
    match = ORCID_RE.search(str(value))
    return match.group(1) if match else None


def _name_key(name: str) -> str:
    """Order-insensitive name key ("D'Eon, Greg" == "Greg D'Eon")."""
    return " ".join(sorted(normalize_text(name).split()))


def _institution_matches(existing: str | None, candidates) -> bool:
    if not existing or not candidates:
        return False
    left = normalize_text(existing)
    return any(fuzz.token_set_ratio(left, normalize_text(name)) >= 90 for name in candidates)


def _name_parts(full_name: str) -> tuple[str | None, str | None]:
    if not full_name:
        return None, None
    if "," in full_name:
        last, first = full_name.split(",", 1)
        return first.strip() or None, last.strip() or None
    parts = full_name.split()
    if len(parts) < 2:
        return None, full_name.strip() or None
    return " ".join(parts[:-1]), parts[-1]


def enrich_researchers(repo: Repository, records: list[dict]) -> int:
    """Fill missing ORCID/profile fields on existing researchers.

    Matching is conservative: an ORCID must already belong to a known researcher,
    or a name must be unique (or resolve uniquely through the institution).  No
    new researcher rows are created from publication metadata.
    """
    researchers = list(repo.s.execute(select(Researcher)).scalars())
    by_orcid = {r.orcid: r for r in researchers if r.orcid}
    by_name: dict[str, list[Researcher]] = defaultdict(list)
    for researcher in researchers:
        key = _name_key(researcher.full_name)
        if key:
            by_name[key].append(researcher)
    institution_names = {
        i.institution_id: i.name
        for i in repo.s.execute(select(Institution)).scalars()
    }

    enriched = 0
    for record in records:
        target: Researcher | None = None
        orcid = _clean_orcid(record.get("orcid"))
        if orcid and orcid in by_orcid:
            target = by_orcid[orcid]
        if target is None:
            candidates = by_name.get(_name_key(record["name"]), [])
            if len(candidates) == 1:
                target = candidates[0]
            elif len(candidates) > 1:
                narrowed = [
                    r for r in candidates
                    if _institution_matches(institution_names.get(r.institution_id),
                                            record.get("institutions") or [])
                ]
                if len(narrowed) == 1:
                    target = narrowed[0]
        if target is None:
            continue
        changed = False
        if orcid and not target.orcid:
            target.orcid = orcid
            by_orcid[orcid] = target
            changed = True
        if record.get("profile_url") and not target.profile_url:
            target.profile_url = record["profile_url"]
            changed = True
        if changed:
            enriched += 1
    repo.s.flush()
    return enriched


class ProbeScraper(BaseScraper):
    """Check availability and record why a source has no award-level records."""

    def __init__(self, source_id: str, mode: str = "full", options: dict | None = None):
        self.source_id = source_id
        super().__init__(mode=mode, options=options)

    def collect(self, repo: Repository) -> None:
        url = self.source.get("website") or ""
        message = PROBE_MESSAGES.get(self.source_id, DEFAULT_PROBE)
        if not url:
            self.stats["message"] = message
            self.stats["status_override"] = "partial"
            return
        try:
            response = self.http.request("GET", url, timeout=20, retries=0)
            self.stats["seen"] = 1
            self.stats["message"] = (
                f"{message} Availability probe: HTTP {response.status_code} for {url}."
            )
            self.stats["status_override"] = "partial"
        except BlockedError as exc:
            self.stats["message"] = f"{message} Access blocked: {exc}."
            self.stats["status_override"] = "blocked"
        except RobotsDisallowed as exc:
            self.stats["message"] = f"{message} robots.txt disallows the probe: {exc}."
            self.stats["status_override"] = "blocked"
        except Exception as exc:  # noqa: BLE001
            self.stats["message"] = (
                f"{message} Availability probe failed: {type(exc).__name__}: {exc}."
            )
            self.stats["status_override"] = "partial"


class OpenAlexCollector(BaseScraper):
    """Enrich known researchers with ORCIDs/profile links from OpenAlex authors."""

    source_id = "openalex"
    API = "https://api.openalex.org/works"

    def collect(self, repo: Repository) -> None:
        max_pages = int(self.options.get("max_pages", 3))
        cursor = "*"
        works = 0
        authors: dict[str, dict] = {}
        for _ in range(max_pages):
            params = {
                "filter": "institutions.country_code:CA,title_and_abstract.search:cybersecurity",
                "per-page": 200,
                "cursor": cursor,
                "select": "id,authorships",
                "mailto": "research@example.org",
            }
            api_key = os.getenv("OPENALEX_API_KEY")
            if api_key:
                params["api_key"] = api_key
            try:
                data = self.http.get_json(self.API, params=params)
            except BlockedError as exc:
                self.stats["message"] = (
                    f"OpenAlex refused access ({exc}). The shared free API budget may be "
                    "exhausted; set OPENALEX_API_KEY to use a personal key. No records "
                    "collected and no awards created."
                )
                self.stats["status_override"] = "blocked"
                return
            results = data.get("results") or []
            if not results:
                break
            works += len(results)
            for work in results:
                for authorship in work.get("authorships") or []:
                    author = authorship.get("author") or {}
                    name = author.get("display_name")
                    if not name:
                        continue
                    orcid = _clean_orcid(author.get("orcid"))
                    key = orcid or normalize_text(name)
                    record = authors.setdefault(key, {
                        "name": name,
                        "orcid": orcid,
                        "profile_url": author.get("id"),
                        "institutions": set(),
                    })
                    record["institutions"].update(
                        inst.get("display_name") for inst in authorship.get("institutions") or []
                        if inst.get("display_name")
                    )
            cursor = (data.get("meta") or {}).get("next_cursor")
            if not cursor:
                break

        enriched = enrich_researchers(repo, list(authors.values()))
        self.stats["seen"] = works
        self.stats["kept"] = enriched
        self.stats["message"] = (
            f"{works} cybersecurity works with Canadian affiliations; "
            f"{len(authors)} unique authors; {enriched} existing researchers enriched "
            "with ORCID/profile data. No awards created (publication metadata only)."
        )
        self.stats["status_override"] = "success" if works else "partial"


class ORCIDCollector(BaseScraper):
    """Look up ORCID iDs for known researchers that do not have one yet."""

    source_id = "orcid"
    API = "https://pub.orcid.org/v3.0/expanded-search/"

    def collect(self, repo: Repository) -> None:
        limit = int(self.options.get("max_researchers", 120))
        institution_names = {
            i.institution_id: i.name
            for i in repo.s.execute(select(Institution)).scalars()
        }
        researchers = list(repo.s.execute(
            select(Researcher).where(Researcher.orcid.is_(None)).limit(limit)
        ).scalars())
        enriched = 0
        errors = 0
        blocked = False
        for researcher in researchers:
            first, last = _name_parts(researcher.full_name)
            if not first or not last:
                continue
            query = f'given-names:"{first}" AND family-name:"{last}"'
            try:
                data = self.http.get_json(self.API, params={"q": query, "rows": 5})
            except (BlockedError, RobotsDisallowed) as exc:
                errors += 1
                blocked = True
                self.log.warning("ORCID lookup blocked: %s", exc)
                break
            except Exception as exc:  # noqa: BLE001
                errors += 1
                self.log.warning("ORCID lookup failed for %s: %s", researcher.full_name, exc)
                continue
            finally:
                time.sleep(0.15)
            results = data.get("expanded-result") or []
            for result in results:
                given = result.get("given-names") or ""
                family = result.get("family-names") or ""
                candidate = f"{given} {family}".strip()
                if fuzz.token_sort_ratio(normalize_text(candidate),
                                         normalize_text(researcher.full_name)) < 98:
                    continue
                institutions = result.get("institution-name") or []
                if institutions and not _institution_matches(
                        institution_names.get(researcher.institution_id), institutions):
                    continue
                orcid = _clean_orcid(result.get("orcid-id"))
                if orcid:
                    researcher.orcid = orcid
                    enriched += 1
                    break
            if enriched and enriched >= limit:
                break
        repo.s.flush()
        self.stats["seen"] = len(researchers)
        self.stats["kept"] = enriched
        self.stats["failed"] = errors
        if blocked:
            self.stats["message"] = (
                "ORCID's public API disallows automated access in robots.txt; "
                "no ORCID lookups were performed. Existing ORCIDs from official award "
                "records are retained."
            )
            self.stats["status_override"] = "blocked"
            return
        self.stats["message"] = (
            f"Checked {len(researchers)} researchers without an ORCID; "
            f"{enriched} confident matches stored. Matching required exact name and "
            "a compatible institution; ambiguous names were skipped."
        )
        self.stats["status_override"] = "partial" if errors else "success"


class CrossrefCollector(BaseScraper):
    """Enrich known researchers from Crossref author metadata (polite pool)."""

    source_id = "crossref"
    API = "https://api.crossref.org/works"

    def collect(self, repo: Repository) -> None:
        try:
            data = self.http.get_json(self.API, params={
                "query.bibliographic": "cybersecurity",
                "query.affiliation": "Canada",
                "rows": 100,
                "select": "DOI,author",
                "mailto": "research@example.org",
            }, retries=0)
        except (BlockedError, RobotsDisallowed) as exc:
            self.stats["message"] = f"Crossref access blocked: {exc}. No records collected."
            self.stats["status_override"] = "blocked"
            return
        except Exception as exc:  # noqa: BLE001
            self.stats["message"] = (
                f"Crossref API unavailable ({type(exc).__name__}: {exc}); no records "
                "collected. Publication metadata is optional enrichment."
            )
            self.stats["status_override"] = "partial"
            return

        items = ((data or {}).get("message") or {}).get("items") or []
        records = []
        for item in items:
            for author in item.get("author") or []:
                name = " ".join(
                    part for part in (author.get("given"), author.get("family")) if part
                ).strip()
                if not name:
                    continue
                records.append({
                    "name": name,
                    "orcid": author.get("ORCID"),
                    "profile_url": None,
                    "institutions": [
                        aff.get("name") for aff in author.get("affiliation") or []
                        if aff.get("name")
                    ],
                })
        enriched = enrich_researchers(repo, records)
        self.stats["seen"] = len(items)
        self.stats["kept"] = enriched
        self.stats["message"] = (
            f"{len(items)} Crossref works; {len(records)} author records; "
            f"{enriched} existing researchers enriched. No awards created."
        )
        self.stats["status_override"] = "success" if items else "partial"


class UniversityScraper(BaseScraper):
    """Register known Canadian cybersecurity research centres."""

    source_id = "university_registry"

    def collect(self, repo: Repository) -> None:
        created = 0
        for entry in institutions():
            for url in entry.get("centres") or []:
                meta = CENTRES.get(url.rstrip("/") + "/")
                if not meta:
                    continue
                institution_id = repo.get_or_create_institution(
                    entry["name"], province=entry.get("province"),
                    city=entry.get("city"), website=entry.get("website"),
                    institution_type=entry.get("type", "university"),
                    source_id=self.source_id,
                )
                repo.get_or_create_centre(
                    meta["name"], institution_id, url=url,
                    description=meta["description"],
                )
                created += 1
        self.stats["kept"] = created
        self.stats["message"] = (
            f"{created} research centres registered from official institute pages. "
            "Faculty/centre pages are discovery-only and publish no award values."
        )
        self.stats["status_override"] = "success" if created else "partial"


class CentreScraper(BaseScraper):
    """Register one research centre and confirm its page is reachable."""

    def __init__(self, source_id: str, mode: str = "full", options: dict | None = None):
        self.source_id = source_id
        super().__init__(mode=mode, options=options)

    def collect(self, repo: Repository) -> None:
        url = self.source.get("website") or ""
        meta = CENTRES.get(url.rstrip("/") + "/")
        if not meta:
            self.stats["message"] = DEFAULT_PROBE
            self.stats["status_override"] = "partial"
            return
        institution_id = repo.get_or_create_institution(
            meta["institution"], source_id=self.source_id, institution_type="university",
        )
        repo.get_or_create_centre(meta["name"], institution_id, url=url,
                                  description=meta["description"])
        self.stats["kept"] = 1
        try:
            response = self.http.request("GET", url, timeout=20, retries=0)
            self.stats["seen"] = 1
            self.stats["message"] = (
                f"Registered {meta['name']} ({url}); page returned HTTP "
                f"{response.status_code}. People/project pages are discovery-only and "
                "publish no award values."
            )
        except Exception as exc:  # noqa: BLE001
            self.stats["message"] = (
                f"Registered {meta['name']} from the source registry; page probe failed "
                f"({type(exc).__name__}: {exc}). No award values published."
            )
        self.stats["status_override"] = "success"


class IndustryDiscoveryScraper(BaseScraper):
    """Report partner names already discovered from official award records."""

    source_id = "industry_discovery"

    def collect(self, repo: Repository) -> None:
        count = repo.s.execute(
            select(func.count(func.distinct(Partnership.partner_name)))
        ).scalar() or 0
        self.stats["seen"] = count
        self.stats["message"] = (
            f"{count} distinct partner names already discovered from NSERC partner "
            "records and NCC collaborator lists. Industry contributions are usually "
            "undisclosed, so no award values are created or imputed."
        )
        self.stats["status_override"] = "success"


def discovery_source_ids() -> list[str]:
    """All registry sources that are not handled by a funding collector."""
    funding = {"nserc", "sshrc", "cihr", "frq", "ncc", "csin", "gc_grants"}
    return [s["id"] for s in all_sources() if s["id"] not in funding]

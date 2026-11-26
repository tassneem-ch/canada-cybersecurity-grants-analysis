"""Government of Canada proactive-disclosure grants and contributions collector.

Group E source ``gc_grants`` covers federal grants, contributions and other
transfer payments published under the proactive-disclosure policy.  It is the
only public, award-level route for departments such as the National Research
Council (NRC), Innovation, Science and Economic Development Canada (ISED),
Public Safety Canada and Defence Research and Development Canada (DRDC).

The portal's bulk CSV is about 2.4 GB, so this collector uses the public search
interface instead.  ``robots.txt`` disallows deep paging (``page=``) and custom
sorting (``sort=``); every request here therefore uses a keyword and, where
useful, a year facet, and only the first result page.  Multiple keyword/year
slices are combined and de-duplicated by the record's canonical URL.

Records are persisted as projects with one ``agreement_value`` award each.
Recipient organisations are created as institutions; the federal department is
stored as the awarding agency and in ``main_research_area``.
"""
from __future__ import annotations

import logging
import re
from urllib.parse import unquote, urljoin

from bs4 import BeautifulSoup

from core.utils import clean_text, fiscal_year_from_date, parse_amount, parse_date, stable_id
from database.repository import Repository
from processing.classification import get_classifier
from scrapers.base import BaseScraper

log = logging.getLogger("ccrf.gc_grants")

SEARCH_URL = "https://search.open.canada.ca/grants/"
RECORD_BASE = "https://search.open.canada.ca"

# Strong cybersecurity search terms (English and French).  Each term is paired
# with every published year facet (2016-2026) to work around the no-paging rule.
TERMS = [
    "cybersecurity", "cyber security", "cybersécurité", "cyber",
    "ransomware", "malware", "encryption", "cryptography", "cryptographie",
    "network security", "sécurité des réseaux", "intrusion detection",
    "vulnerability", "vulnérabilité", "phishing", "hameçonnage",
    "zero trust", "threat intelligence", "digital forensics", "cyberattack",
]
YEARS = list(range(2016, 2027))

# Departments whose proactive-disclosure records are especially relevant to the
# research-funding question.  Queried by facet as well as by keyword.
TARGET_ORGS = ["nrc-cnrc", "ised-isde", "ps-sp", "dnd-mdn", "csa-asc", "opc-cpvp"]

_FIELD_LABELS = ("Agreement", "Agreement Number", "Duration", "Description",
                 "Organization", "Program Name", "Location", "Recipient")


def _text(node) -> str:
    return clean_text(node.get_text(" ", strip=True)) if node else ""


def _institution_type(org_type: str, name: str) -> str:
    low = f"{org_type} {name}".lower()
    if "university" in low or "universit" in low or "college" in low:
        return "university"
    if "for-profit" in low or "company" in low or "business" in low or "inc." in low:
        return "company"
    if "not-for-profit" in low or "non-profit" in low:
        return "nonprofit"
    if "government" in low or "crown" in low:
        return "government"
    if "institute" in low or "research" in low:
        return "research_centre"
    return "other"


def _parse_card(card, page_url: str) -> dict | None:
    link = card.find("a", href=re.compile(r"/grants/record/"))
    if not link:
        return None
    href = link.get("href", "").split("?")[0]
    record_url = urljoin(RECORD_BASE, href)
    record_key = unquote(href.rsplit("/", 1)[-1])

    recipient = _text(link)
    headings = card.find_all("h4")
    amount_text = _text(headings[1]) if len(headings) > 1 else ""
    date_text = _text(headings[2]) if len(headings) > 2 else ""
    if not date_text:
        h5 = card.find("h5")
        date_text = _text(h5)

    fields: dict[str, str] = {}
    for block in card.find_all("div", class_="col-sm-12"):
        strong = block.find("strong")
        if not strong:
            continue
        label = _text(strong).rstrip(":").strip()
        value = _text(block)
        if label and value.lower().startswith(label.lower()):
            value = value[len(label):].lstrip(" :")
        if label in _FIELD_LABELS and label not in fields:
            fields[label] = value
    org_type = ""
    first = card.find("div", class_="col-sm-12")
    if first and not first.find("strong"):
        org_type = _text(first)

    return {
        "record_key": record_key,
        "record_url": record_url,
        "recipient": recipient,
        "amount_text": amount_text,
        "date_text": date_text,
        "agreement_title": fields.get("Agreement", ""),
        "agreement_number": fields.get("Agreement Number", ""),
        "duration": fields.get("Duration", ""),
        "description": fields.get("Description", ""),
        "department": fields.get("Organization", ""),
        "program": fields.get("Program Name", ""),
        "location": fields.get("Location", ""),
        "org_type": org_type,
        "page_url": page_url,
    }


class GCGrantsScraper(BaseScraper):
    source_id = "gc_grants"

    def collect(self, repo: Repository) -> None:
        classifier = get_classifier()
        records: dict[str, dict] = {}
        failures = 0
        years = self.year_filter(YEARS)

        for term in TERMS:
            for year in years:
                params = {"search_text": term, "year": year}
                try:
                    html = self.http.get_text(SEARCH_URL, params=params)
                except Exception as exc:  # noqa: BLE001
                    failures += 1
                    self.log.warning("search failed %r %s: %s", term, year, exc)
                    continue
                page_url = f"{SEARCH_URL}?search_text={term}&year={year}"
                soup = BeautifulSoup(html, "lxml")
                cards = soup.select("div.row.mrgn-bttm-xl.mrgn-lft-md")
                if not cards:
                    cards = [d for d in soup.find_all("div", class_="row")
                             if d.find("a", href=re.compile(r"/grants/record/"))]
                for card in cards:
                    parsed = _parse_card(card, page_url)
                    if parsed:
                        records.setdefault(parsed["record_key"], parsed)

        # Department slices catch records whose wording does not repeat a keyword.
        for org in TARGET_ORGS:
            for year in years:
                params = {"owner_org": org, "year": year, "search_text": "cyber"}
                try:
                    html = self.http.get_text(SEARCH_URL, params=params)
                except Exception as exc:  # noqa: BLE001
                    failures += 1
                    self.log.warning("org search failed %s %s: %s", org, year, exc)
                    continue
                soup = BeautifulSoup(html, "lxml")
                for card in soup.select("div.row.mrgn-bttm-xl.mrgn-lft-md"):
                    parsed = _parse_card(card, f"{SEARCH_URL}?owner_org={org}&year={year}")
                    if parsed:
                        records.setdefault(parsed["record_key"], parsed)

        self.stats["assets"] = len(records)
        self.stats["message"] = f"{len(records)} unique agreement records; {failures} query failures"
        self.log.info("gc_grants: %s unique records from %s queries", len(records),
                      len(TERMS) * len(years) + len(TARGET_ORGS) * len(years))

        for record in records.values():
            self.note_seen()
            haystack = " ".join(filter(None, (record["agreement_title"], record["description"],
                                              record["program"])))
            if not classifier.may_match_any(haystack):
                continue
            result = classifier.classify(record["agreement_title"], record["description"],
                                         extra=record["program"])
            if not result.is_relevant:
                continue

            title = record["agreement_title"] or record["description"][:300]
            if not title:
                title = f"{record['recipient']} agreement {record['agreement_number']}".strip()
            level = "A" if record["agreement_title"] else "B"

            raw_id = repo.save_raw(self.source_id, record["record_url"], record,
                                   locator=record["record_key"],
                                   evidence_type="proactive_disclosure")
            project_id = repo.upsert_project(
                f"gc_grants:{record['record_key']}", title,
                title_original=title, description=record["description"],
                main_research_area=record["program"] or record["department"],
                start_date=parse_date(record["date_text"]),
                status="awarded", project_url=record["record_url"],
                source_id=self.source_id, verification_level=level, confidence=95.0,
                raw_id=raw_id,
                notes=(f"Government of Canada proactive disclosure; department "
                       f"{record['department'] or 'unknown'}; agreement value."),
            )
            repo.upsert_classification(project_id, result)

            if record["recipient"]:
                institution_id = repo.get_or_create_institution(
                    record["recipient"], country="Canada",
                    institution_type=_institution_type(record["org_type"], record["recipient"]),
                    source_id=self.source_id,
                )
                repo.link_project_institution(project_id, institution_id, "recipient",
                                              confidence=95.0, source_id=self.source_id)

            amount = parse_amount(record["amount_text"])
            start = parse_date(record["date_text"])
            if amount is not None:
                repo.upsert_award(
                    project_id=project_id,
                    agency=record["department"] or "Government of Canada",
                    agency_source_id=self.source_id,
                    program=record["program"] or "Proactive disclosure",
                    amount=amount, currency="CAD",
                    award_year=start.year if start else None,
                    fiscal_year=fiscal_year_from_date(start) if start else None,
                    amount_type="agreement_value",
                    grant_identifier=record["agreement_number"] or record["record_key"],
                    source_url=record["record_url"], source_id=self.source_id,
                    evidence_level=level, confidence=95.0,
                    component_key=record["record_key"],
                )
            repo.add_evidence("project", project_id, source_id=self.source_id,
                              source_url=record["record_url"],
                              evidence_type="proactive_disclosure", raw_id=raw_id,
                              confidence=95.0)
            self.note_kept()


class GovernmentScraper(GCGrantsScraper):
    """Backwards-compatible alias used by the source registry."""

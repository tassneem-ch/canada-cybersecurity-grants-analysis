"""Government of Canada proactive-disclosure grants and contributions collector.

Group E source ``gc_grants`` covers federal grants, contributions and other
transfer payments published under the proactive-disclosure policy.  It is the
only public, award-level route for departments such as the National Research
Council (NRC), Innovation, Science and Economic Development Canada (ISED),
Public Safety Canada and Defence Research and Development Canada (DRDC).

Two collection modes are supported:

``full`` / ``incremental`` (default)
    Query the public search interface by keyword and year.  ``robots.txt``
    disallows deep paging (``page=``) and custom sorting (``sort=``), so only
    the first result page is read per slice.  Fast, but partial.

``bulk``
    Stream the published 2.4 GB proactive-disclosure CSV once and filter it
    locally.  This is the authoritative, complete federal dataset (about 1.38
    million agreement rows, including amendments).  Amendments are collapsed
    to the highest ``amendment_number`` so the latest total value is used, and
    the CSV is cached under ``data/raw/gc_grants/`` for resumable re-runs.

Records are persisted as projects with one ``agreement_value`` award each.
Recipient organisations are created as institutions (with province/country
when published); the federal department is stored as the awarding agency and
in ``main_research_area``.
"""
from __future__ import annotations

import json
import logging
import re
import time
from datetime import datetime, timezone
from urllib.parse import quote, unquote, urljoin

import requests
from bs4 import BeautifulSoup
from sqlalchemy import select

from core.utils import (
    clean_text,
    fast_fold,
    fiscal_year_from_date,
    normalize_text,
    parse_amount,
    parse_date,
    stable_id,
)
from database.models import Award, Project
from database.repository import Repository
from processing.classification import get_classifier
from scrapers.base import BaseScraper
from scrapers.http import BlockedError, RobotsDisallowed

try:  # Optional C extension used only by the high-volume bulk prefilter.
    import ahocorasick
except ImportError:  # pragma: no cover - exercised only without the dependency
    ahocorasick = None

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
#: Cyber-specific anchors for the bulk CSV.  Generic taxonomy terms such as
#: ``securite``, ``identity``, ``data``, ``awareness`` or ``misinformation``
#: match thousands of non-cyber federal grants (boating safety, pride events,
#: misinformation research), so the bulk loader requires one of these phrases
#: before running the full classifier.  Terms are accent-folded and matched
#: after punctuation folding.
BULK_TERMS = (
    # Core cyber
    "cyber", "cybersecurity", "cyber security", "cyberattack", "cyber attack",
    "cybercrime", "cyber crime", "cyber threat", "cyber risk", "cyber incident",
    "cyber resilience", "cyber hygiene", "cyber defence", "cyber defense",
    "cyber policy", "cyber law", "cyber governance", "cyber insurance",
    "cyber espionage", "cyber warfare", "cyber operation", "cyber range",
    "cyber exercise", "cyber capacity", "cyber diplomacy", "cyber deterrence",
    "cyber sovereignty", "cyber awareness", "cyber training", "cyber education",
    "cyber workforce", "cyber skills", "cyber literacy",
    # Malware and attacks
    "ransomware", "ransom ware", "malware", "malicious software", "malicious code",
    "trojan horse", "spyware", "adware", "rootkit", "keylogger", "botnet",
    "backdoor", "zero day", "zero-day", "exploit development", "exploit kit",
    "zero day exploit", "malicious payload", "command and control",
    "phishing", "spear phishing", "social engineering", "online fraud",
    "identity theft", "credential theft", "data breach", "data leak",
    "data exfiltration", "denial of service", "ddos",
    # Privacy and cryptography
    "data protection", "privacy preserving", "privacy enhancing",
    "differential privacy", "anonymization", "de anonymization",
    "confidential computing", "secure multi party", "homomorphic encryption",
    "secure computation", "zero knowledge", "side channel", "covert channel",
    "steganography", "watermarking", "cryptography", "cryptographic",
    "encryption", "block cipher", "stream cipher", "cipher suite",
    "cryptanalysis", "key management", "public key",
    "private key", "elliptic curve", "post quantum", "quantum safe",
    "quantum resistant", "quantum communication", "quantum key distribution",
    "lattice based", "isogeny", "hash function",
    "digital signature", "public key infrastructure", "blockchain security",
    "smart contract security", "distributed ledger",
    # Network and systems
    "network security", "firewall", "intrusion detection", "intrusion prevention",
    "security operations", "incident response", "threat intelligence",
    "threat hunting", "vulnerability management", "patch management",
    "penetration testing", "red team", "blue team", "purple team", "fuzzing",
    "secure coding", "code injection", "buffer overflow", "sql injection",
    "cross site scripting", "cross site request forgery", "web security",
    "application security", "software security", "supply chain security",
    "software supply chain", "container security", "kubernetes security",
    "cloud security", "serverless security", "api security", "endpoint security",
    "antivirus", "endpoint detection and response",
    "extended detection and response", "zero trust", "virtual private network",
    "dns security", "bgp security", "routing security", "wireless security",
    "wifi security", "5g security", "bluetooth security", "rfid security",
    "nfc security", "iot security", "internet of things security",
    "embedded security", "firmware security", "hardware security",
    "side channel attack", "physical unclonable function",
    "trusted execution environment", "secure boot", "remote attestation",
    "software attestation",
    # Infrastructure and cyber-physical
    "critical infrastructure security", "critical infrastructure protection",
    "scada", "industrial control system", "operational technology",
    "ot security", "modbus", "smart grid security", "cyber physical",
    "cyberphysical", "autonomous vehicle security", "drone security",
    "satellite security", "space security",
    # Identity and access
    "access control", "authentication", "authorization", "identity and access",
    "identity management", "federated identity", "digital identity",
    "biometric", "multi factor",
    "password", "credential", "privilege escalation", "least privilege",
    "role based access", "attribute based access",
    # Forensics
    "digital forensics", "computer forensics", "forensic analysis",
    "evidence acquisition", "memory forensics", "mobile forensics",
    "network forensics", "incident forensics",
    # AI security
    "ai security", "adversarial machine learning", "adversarial ai",
    "machine learning security", "model poisoning", "data poisoning",
    "evasion attack", "model extraction", "membership inference",
    "model inversion", "backdoor attack", "trustworthy ai",
    "privacy preserving machine learning", "federated learning security",
    # French (accent-folded)
    "cybersecurite", "cyberattaque", "cybercriminalite", "menace cyber",
    "risque cyber", "incident cyber", "resilience cyber", "hygiene cyber",
    "rancongiciel", "logiciel malveillant", "logiciel espion", "porte derobee",
    "jour zero", "harponnage", "ingenierie sociale", "fraude en ligne",
    "vol d identite", "vol de donnees", "fuite de donnees",
    "exfiltration de donnees", "protection des donnees",
    "confidentialite differentielle", "anonymisation",
    "calcul multipartite securise", "chiffrement homomorphe", "canal cache",
    "steganographie", "cryptographie", "cryptanalyse", "chiffrement",
    "gestion des cles", "courbe elliptique", "post quantique",
    "resistant aux ordinateurs quantiques", "signature numerique",
    "securite de la chaine de blocs", "contrat intelligent",
    "registre distribue", "securite des reseaux", "pare feu",
    "detection d intrusion", "prevention d intrusion", "gestion des incidents",
    "reponse aux incidents", "renseignement sur les menaces",
    "chasse aux menaces", "gestion des vulnerabilites",
    "test d intrusion", "equipe rouge", "equipe bleue", "fuzzing",
    "codage securise", "injection de code", "debordement de tampon",
    "injection sql", "securite des applications", "securite des logiciels",
    "chaine d approvisionnement logicielle", "securite des conteneurs",
    "securite de kubernetes", "securite infonuagique", "securite des api",
    "securite des points terminaux", "antivirus", "confiance zero",
    "reseau prive virtuel", "securite dns", "securite bgp",
    "securite du routage", "securite sans fil", "securite wifi",
    "securite 5g", "securite bluetooth", "securite rfid", "securite nfc",
    "securite iot", "securite des objets connectes", "securite embarquee",
    "securite des micrologiciels", "securite materielle",
    "attaque par canal auxiliaire", "environnement d execution de confiance",
    "demarrage securise", "securite des infrastructures critiques",
    "protection des infrastructures critiques", "scada",
    "systeme de controle industriel", "technologie operationnelle",
    "securite ot", "modbus", "reseau intelligent", "cyberphysique",
    "controle d acces", "authentification", "autorisation",
    "identite et acces", "gestion des identites", "identite federee",
    "biometrie", "multifacteur", "mot de passe", "escalade de privileges",
    "moindre privilege", "acces base sur les roles",
    "acces base sur les attributs", "informatique judiciaire",
    "analyse judiciaire", "acquisition de preuves",
    "investigation de la memoire", "investigation mobile",
    "investigation reseau", "securite de l ia",
    "apprentissage automatique adversarial", "empoisonnement de donnees",
    "extraction de modele", "inference d appartenance",
    "attaque par porte derobee", "ia de confiance",
    "securite de l apprentissage federe", "sensibilisation a la cybersecurite",
    "formation en cybersecurite", "education en cybersecurite",
    "main d oeuvre cyber", "competences cyber", "litteratie cyber",
)

#: Anchors that are too generic to prove cyber relevance from a title alone
#: (physical access control, identity strategy, privacy law, civil
#: infrastructure). They still count for the full-text anchor gate, but a
#: description-only match must also be high-confidence and in a core category.
TITLE_EXCLUDE = {
    "trojan horse",
    "access control", "authentication", "authorization", "identity and access",
    "identity management", "federated identity", "biometric", "multi factor",
    "password", "credential", "privilege escalation", "least privilege",
    "role based access", "attribute based access", "data protection",
    "critical infrastructure security", "critical infrastructure protection",
    "supply chain security", "software supply chain",
    "controle d acces", "authentification", "autorisation",
    "identite et acces", "gestion des identites", "identite federee",
    "biometrie", "multifacteur", "mot de passe", "escalade de privileges",
    "moindre privilege", "acces base sur les roles",
    "acces base sur les attributs", "protection des donnees",
    "securite des infrastructures critiques",
    "protection des infrastructures critiques",
}

TITLE_TERMS = tuple(sorted(set(BULK_TERMS) - TITLE_EXCLUDE))

#: Core technical categories that may recover a numeric-title record when the
#: classifier is very confident. Generic business/privacy/capacity categories
#: are excluded.
NUMERIC_TITLE_CATEGORIES = {
    "network_security", "ai_cybersecurity", "ml_security", "cryptography",
    "post_quantum", "cloud_security", "distributed_systems_security",
    "software_app_security", "malware", "intrusion_detection",
    "digital_forensics", "iot_security", "ics_security",
    "blockchain_security", "identity_access", "authentication",
    "secure_communications",
}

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


BULK_URL = (
    "https://open.canada.ca/data/dataset/432527ab-7aac-45b5-81d6-7597107a7013/"
    "resource/1d15a62f-5656-49ad-8c88-f40ce689d831/download/grants.csv"
)
#: The published CSV is about 2.46 GB. A partial download must never be
#: mistaken for a complete one, so the floor is deliberately close to that.
BULK_MIN_BYTES = 2_400_000_000
BULK_FILENAME = "grants.csv"


def _first_text(*values) -> str:
    """Return the first non-empty value, keeping the English half of ``EN|FR``."""
    for value in values:
        text = clean_text(value)
        if text:
            return text.split("|")[0].strip()
    return ""


def _fiscal_year_from_ref(ref: str | None) -> int | None:
    """Parse fiscal year from ``DDD-YYYY-YYYY-QX-...`` reference numbers."""
    match = re.match(r"^\d{3}-(\d{4})-(\d{4})-Q[1-4]", clean_text(ref) or "")
    return int(match.group(1)) if match else None


def _grant_keys(value: str | None) -> tuple[str, str]:
    """Return (folded, digits-only) keys for matching agreement identifiers."""
    folded = normalize_text(value or "")
    return folded, re.sub(r"\D", "", folded)


def _bulk_key(row: dict) -> tuple[str, str]:
    org = normalize_text(clean_text(row.get("owner_org")) or "")
    number = normalize_text(
        clean_text(row.get("agreement_number"))
        or clean_text(row.get("ref_number"))
        or ""
    )
    return org, number


def _amendment(row: dict) -> int:
    try:
        return int(float(row.get("amendment_number") or 0))
    except (TypeError, ValueError):
        return 0


def _bulk_text(row: dict) -> str:
    parts = [
        row.get("agreement_title_en"), row.get("agreement_title_fr"),
        row.get("description_en"), row.get("description_fr"),
        row.get("prog_name_en"), row.get("prog_name_fr"),
        row.get("prog_purpose_en"), row.get("prog_purpose_fr"),
        row.get("expected_results_en"), row.get("expected_results_fr"),
        row.get("additional_information_en"), row.get("additional_information_fr"),
        row.get("coverage"),
    ]
    # Descriptions can be several kilobytes; the first few thousand characters
    # carry the signal and keep folding/classification fast.
    return " ".join(part for part in parts if part)[:6000]


def _recipient(row: dict) -> str:
    return _first_text(
        row.get("recipient_legal_name"),
        row.get("recipient_operating_name"),
        row.get("research_organization_name"),
    )


def _country(value: str | None) -> str:
    code = (clean_text(value) or "").upper()
    return "Canada" if code in {"CA", "CAN", "CANADA"} else code


def _bulk_record(match_row: dict, latest_row: dict) -> dict:
    """Map a matched CSV row plus its latest amendment to the internal schema."""
    agreement_number = _first_text(
        latest_row.get("agreement_number"), match_row.get("agreement_number")
    )
    ref_number = _first_text(
        latest_row.get("ref_number"), match_row.get("ref_number")
    )
    owner_org = _first_text(
        latest_row.get("owner_org"), match_row.get("owner_org")
    )
    title = _first_text(
        match_row.get("agreement_title_en"), match_row.get("agreement_title_fr"),
        match_row.get("description_en"), match_row.get("description_fr"),
        latest_row.get("agreement_title_en"), latest_row.get("agreement_title_fr"),
    )
    description = _first_text(
        match_row.get("description_en"), match_row.get("description_fr"),
        latest_row.get("description_en"), latest_row.get("description_fr"),
    )
    program = _first_text(
        match_row.get("prog_name_en"), match_row.get("prog_name_fr"),
        latest_row.get("prog_name_en"), latest_row.get("prog_name_fr"),
    )
    department = _first_text(
        latest_row.get("owner_org_title"), match_row.get("owner_org_title")
    )
    recipient = _recipient(latest_row) or _recipient(match_row)
    start = parse_date(latest_row.get("agreement_start_date"))
    end = parse_date(latest_row.get("agreement_end_date"))
    fiscal_year = _fiscal_year_from_ref(ref_number) or fiscal_year_from_date(start)
    amount = parse_amount(latest_row.get("agreement_value"))
    foreign = clean_text(latest_row.get("foreign_currency_type")) or ""
    extra = " ".join(
        part for part in (
            program,
            match_row.get("prog_purpose_en"), match_row.get("prog_purpose_fr"),
            match_row.get("expected_results_en"), match_row.get("expected_results_fr"),
            match_row.get("additional_information_en"),
            match_row.get("additional_information_fr"),
            match_row.get("coverage"),
        ) if part
    )
    additional = (
        (match_row.get("additional_information_en") or "")
        + " "
        + (match_row.get("additional_information_fr") or "")
    ).lower()
    status = "terminated" if "termination" in additional else "awarded"
    identifier = ref_number or agreement_number
    record_url = (
        f"https://search.open.canada.ca/grants/record/{quote(identifier, safe='')}"
        if identifier else BULK_URL
    )
    notes = (
        f"Bulk proactive disclosure; department {department or 'unknown'}; "
        f"agreement {agreement_number or ref_number or 'unknown'}; "
        f"amendment {_amendment(latest_row)}; fiscal year {fiscal_year or 'unknown'}."
    )
    if foreign:
        notes += f" Foreign currency reported: {foreign}."
    return {
        "owner_org": owner_org,
        "agreement_number": agreement_number,
        "ref_number": ref_number,
        "title": title,
        "description": description,
        "program": program,
        "department": department,
        "recipient": recipient,
        "province": clean_text(latest_row.get("recipient_province")) or "",
        "country": _country(latest_row.get("recipient_country")),
        "amount": amount,
        "currency": "CAD",
        "start": start,
        "end": end,
        "fiscal_year": fiscal_year,
        "status": status,
        "record_url": record_url,
        "notes": notes,
        "extra": extra,
        "evidence_level": "A" if title else "B",
        "component_key": f"bulk:{normalize_text(agreement_number or ref_number or identifier)}",
    }


_BULK_AUTOMATON = None


def _bulk_automaton():
    """Build (once) an Aho-Corasick automaton of cyber-specific anchors."""
    global _BULK_AUTOMATON
    if _BULK_AUTOMATON is not None:
        return _BULK_AUTOMATON
    if ahocorasick is None:
        return None
    automaton = ahocorasick.Automaton()
    for term in set(BULK_TERMS):
        automaton.add_word(term, term)
    automaton.make_automaton()
    _BULK_AUTOMATON = automaton
    return automaton


def _bulk_prefilter(text: str) -> bool:
    """True when the text contains a curated cyber-specific anchor.

    Generic taxonomy terms (``securite``, ``identity``, ``data``, ``awareness``,
    ``misinformation``) are deliberately excluded: on the federal disclosure
    they match boating-safety, pride-event and misinformation grants.
    """
    if not text:
        return False
    folded = fast_fold(text)
    automaton = _bulk_automaton()
    if automaton is None:  # pragma: no cover - fallback without the C extension
        return any(term in folded for term in BULK_TERMS)
    for _ in automaton.iter(folded):
        return True
    return False


_TITLE_AUTOMATON = None


def _title_automaton():
    global _TITLE_AUTOMATON
    if _TITLE_AUTOMATON is not None:
        return _TITLE_AUTOMATON
    if ahocorasick is None:
        return None
    automaton = ahocorasick.Automaton()
    for term in TITLE_TERMS:
        automaton.add_word(term, term)
    automaton.make_automaton()
    _TITLE_AUTOMATON = automaton
    return automaton


def _bulk_title_match(text: str) -> bool:
    """True when the title itself contains a core cyber-specific anchor."""
    if not text:
        return False
    folded = fast_fold(text)
    automaton = _title_automaton()
    if automaton is None:  # pragma: no cover - fallback without the C extension
        return any(term in folded for term in TITLE_TERMS)
    for _ in automaton.iter(folded):
        return True
    return False


def _is_placeholder_title(title: str) -> bool:
    """True for numeric/very short titles such as ``515446``."""
    text = (title or "").strip()
    return bool(text) and (text.isdigit() or len(text) <= 3)


def _bulk_title_ok(title: str, result) -> bool:
    """Decide whether a bulk record's title is specific enough to keep.

    A core cyber anchor in the title always passes. A numeric/placeholder title
    is recovered only for a very confident, core-technical classification.
    """
    if _bulk_title_match(title):
        return True
    if not _is_placeholder_title(title):
        return False
    return (
        result.verification_status == "auto_accepted"
        and result.relevance_score >= 9.0
        and result.main_category in NUMERIC_TITLE_CATEGORIES
    )


def _select_bulk_rows(rows, classifier, *, years=None, max_rows=None, progress=None):
    """Select cyber-relevant agreements and keep the latest amendment.

    Returns ``(selected, seen, skipped_no_key)`` where ``selected`` maps the
    agreement key to ``{"match", "latest", ...}``. ``match`` is the latest row
    that passed the keyword prefilter; ``latest`` is the highest-amendment row
    for the same agreement, so amounts reflect the current total.
    """
    selected: dict[tuple[str, str], dict] = {}
    seen = 0
    skipped_no_key = 0
    for row in rows:
        if max_rows is not None and seen >= max_rows:
            break
        seen += 1
        key = _bulk_key(row)
        if not key[1]:
            skipped_no_key += 1
            continue
        fiscal_year = _fiscal_year_from_ref(row.get("ref_number")) or \
            fiscal_year_from_date(parse_date(row.get("agreement_start_date")))
        if years and fiscal_year not in years:
            continue

        matches = _bulk_prefilter(_bulk_text(row))
        amendment = _amendment(row)
        entry = selected.get(key)
        if entry is None:
            if not matches:
                continue
            selected[key] = {
                "match": row,
                "latest": row,
                "match_amendment": amendment,
                "latest_amendment": amendment,
            }
        else:
            if amendment >= entry["latest_amendment"]:
                entry["latest"] = row
                entry["latest_amendment"] = amendment
            if matches and amendment >= entry["match_amendment"]:
                entry["match"] = row
                entry["match_amendment"] = amendment

        if progress and seen % 100_000 == 0:
            progress(seen, len(selected))
    return selected, seen, skipped_no_key


def _existing_award_map(repo: Repository) -> dict[str, Award]:
    """Index existing gc_grants awards by folded and digits-only identifiers."""
    awards = repo.s.execute(
        select(Award).where(Award.agency_source_id == "gc_grants")
    ).scalars()
    out: dict[str, Award] = {}
    for award in awards:
        folded, digits = _grant_keys(award.grant_identifier)
        if folded:
            out.setdefault(folded, award)
        if digits:
            out.setdefault(digits, award)
    return out


def _lookup_award(existing: dict[str, Award], grant_identifier: str | None) -> Award | None:
    folded, digits = _grant_keys(grant_identifier)
    return existing.get(folded) or (existing.get(digits) if digits else None)


class GCGrantsScraper(BaseScraper):
    source_id = "gc_grants"

    def collect(self, repo: Repository) -> None:
        if self.mode == "bulk":
            self.bulk_collect(repo)
            return
        classifier = get_classifier()
        existing_awards = _existing_award_map(repo)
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

            # The bulk loader is authoritative for agreements it has covered.
            # Do not create a second award for the same agreement when an
            # incremental search run sees it again.
            existing = _lookup_award(
                existing_awards, record["agreement_number"] or record["record_key"]
            )
            if existing and (existing.component_key or "").startswith("bulk:"):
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

    # ------------------------------------------------------------------
    # Bulk CSV mode (complete federal coverage)
    # ------------------------------------------------------------------
    def _bulk_path(self):
        return self.asset_path(BULK_FILENAME)

    def _bulk_total_size(self, existing: int) -> int | None:
        """Ask the CDN for the total size without downloading the body."""
        resp = None
        try:
            resp = self.http.request(
                "GET", BULK_URL,
                headers={"Range": f"bytes={existing}-{existing}"},
                stream=True, timeout=60, retries=2,
            )
            if resp.status_code == 206:
                match = re.search(r"/(\d+)$", resp.headers.get("Content-Range", ""))
                return int(match.group(1)) if match else None
            if resp.status_code == 200:
                length = resp.headers.get("Content-Length")
                return int(length) if length and length.isdigit() else None
        except (BlockedError, RobotsDisallowed):
            raise
        except (requests.exceptions.RequestException, OSError, RuntimeError) as exc:
            self.log.warning("Could not determine bulk CSV size: %s", exc)
        finally:
            if resp is not None:
                resp.close()
        return None

    def _download_bulk(self):
        """Download the 2.4 GB CSV in resumable 32 MB ranges.

        The CDN occasionally resets long connections or DNS resolution. Small
        range requests are retried individually, so a multi-gigabyte transfer
        survives transient failures without restarting.
        """
        path = self._bulk_path()
        refresh = bool(self.options.get("refresh"))
        min_bytes = int(self.options.get("bulk_min_bytes", BULK_MIN_BYTES))
        chunk_size = int(self.options.get("bulk_chunk_bytes", 32 * 1024 * 1024))
        attempts = int(self.options.get("download_attempts", 8))

        if refresh and path.exists():
            path.unlink()
        existing = path.stat().st_size if path.exists() else 0
        if existing >= min_bytes:
            self.log.info("Using cached bulk CSV (%s bytes)", existing)
            return path

        total = self._bulk_total_size(existing)
        if total is None:
            raise RuntimeError(f"Could not determine the size of {BULK_URL}")
        if existing > total:
            path.unlink()
            existing = 0
        required_total = max(min_bytes, total)
        self.log.info(
            "Bulk CSV: %s of %s bytes present; downloading in %s MB ranges",
            existing, total, chunk_size // (1024 * 1024),
        )

        start_size = existing
        started = time.time()
        last_log = existing
        while existing < total:
            end = min(existing + chunk_size - 1, total - 1)
            chunk = None
            for attempt in range(1, attempts + 1):
                resp = None
                try:
                    resp = self.http.request(
                        "GET", BULK_URL,
                        headers={"Range": f"bytes={existing}-{end}"},
                        stream=True, timeout=180, retries=1,
                    )
                    if resp.status_code == 416:
                        break
                    if resp.status_code == 200:
                        # Range ignored: stream the whole file to disk.
                        with open(path, "wb") as fh:
                            for data in resp.iter_content(1 << 20):
                                if data:
                                    fh.write(data)
                        existing = path.stat().st_size
                        chunk = b""
                        break
                    if resp.status_code != 206:
                        raise RuntimeError(f"Unexpected HTTP {resp.status_code}")
                    content_range = resp.headers.get("Content-Range", "")
                    match = re.search(r"bytes (\d+)-(\d+)/(\d+)", content_range)
                    if not match:
                        raise RuntimeError(f"Missing Content-Range: {content_range!r}")
                    start, stop, size = map(int, match.groups())
                    if start != existing:
                        raise RuntimeError(f"Range mismatch: asked {existing}, got {start}")
                    if size != total:
                        total = size
                        required_total = max(required_total, size)
                    expected_len = stop - start + 1
                    data = resp.content
                    if len(data) != expected_len:
                        raise RuntimeError(
                            f"Short range: {len(data)} of {expected_len} bytes")
                    chunk = data
                    break
                except (BlockedError, RobotsDisallowed):
                    raise
                except (requests.exceptions.RequestException, OSError, RuntimeError) as exc:
                    self.log.warning(
                        "Range %s-%s failed (attempt %d/%d): %s",
                        existing, end, attempt, attempts, exc,
                    )
                    if attempt >= attempts:
                        raise
                    time.sleep(min(15 * attempt, 120))
                finally:
                    if resp is not None:
                        resp.close()

            if chunk is None:
                break
            if chunk:
                with open(path, "ab") as fh:
                    fh.write(chunk)
                existing += len(chunk)
            if existing - last_log >= 256 * 1024 * 1024:
                last_log = existing
                elapsed = max(time.time() - started, 0.1)
                self.log.info(
                    "Downloaded %.0f MB (%.1f MB/s)",
                    existing / 1e6, (existing - start_size) / 1e6 / elapsed,
                )

        total_now = path.stat().st_size if path.exists() else 0
        if total_now < required_total:
            raise RuntimeError(
                f"Bulk CSV download incomplete ({total_now} of {required_total} bytes): {BULK_URL}"
            )
        self.note_asset()
        meta_path = self.asset_path(BULK_FILENAME + ".meta.json")
        meta_path.write_text(
            json.dumps(
                {
                    "url": BULK_URL,
                    "bytes": total,
                    "expected_bytes": required_total,
                    "downloaded_at": datetime.now(timezone.utc).isoformat(),
                },
                indent=2,
            ),
            encoding="utf-8",
        )
        return path

    def bulk_collect(self, repo: Repository) -> None:
        """Stream the full federal CSV, keep cyber agreements and collapse amendments."""
        path = self._download_bulk()
        classifier = get_classifier()
        existing_awards = _existing_award_map(repo)
        max_rows = self.options.get("max_rows")
        max_rows = int(max_rows) if max_rows else None
        selected_years = {int(year) for year in self.options.get("years", [])} or None

        started = time.time()

        def _progress(scanned: int, candidates: int) -> None:
            elapsed = max(time.time() - started, 0.1)
            self.log.info(
                "Bulk CSV: %s rows scanned, %s candidate agreements (%.0f rows/s)",
                f"{scanned:,}", f"{candidates:,}", scanned / elapsed,
            )

        selected, seen, skipped_no_key = _select_bulk_rows(
            self.stream_rows(path),
            classifier,
            years=selected_years,
            max_rows=max_rows,
            progress=_progress,
        )

        self.stats["seen"] = seen
        self.stats["assets"] = max(self.stats.get("assets", 0), 1)
        kept = 0
        failed = 0
        title_gated = 0
        for entry in selected.values():
            record = None
            try:
                record = _bulk_record(entry["match"], entry["latest"])
                if not record["title"] and not record["description"]:
                    continue
                result = classifier.classify(
                    record["title"], record["description"], extra=record["extra"]
                )
                if not result.is_relevant:
                    # The latest amendment may have changed the wording; retry
                    # with the latest version before discarding the agreement.
                    latest_title = _first_text(
                        entry["latest"].get("agreement_title_en"),
                        entry["latest"].get("agreement_title_fr"),
                    )
                    latest_desc = _first_text(
                        entry["latest"].get("description_en"),
                        entry["latest"].get("description_fr"),
                    )
                    if latest_title or latest_desc:
                        alt = classifier.classify(
                            latest_title or record["title"],
                            latest_desc or record["description"],
                            extra=record["extra"],
                        )
                        if alt.is_relevant:
                            result = alt
                            record["title"] = latest_title or record["title"]
                            record["description"] = latest_desc or record["description"]
                if not result.is_relevant:
                    continue
                # Require a core cyber anchor in the title. Description-only
                # matches were the main remaining source of false positives
                # (drug discovery, police training, physical access control).
                if not _bulk_title_ok(record["title"], result):
                    title_gated += 1
                    continue
                self._persist_bulk(repo, record, result, existing_awards)
                kept += 1
            except Exception as exc:  # noqa: BLE001
                failed += 1
                identifier = (record or {}).get("agreement_number") or \
                    (record or {}).get("ref_number")
                self.log.warning("Bulk record failed %s: %s", identifier, exc)

        self.stats["kept"] = kept
        self.stats["failed"] = failed
        self.stats["title_gated"] = title_gated
        elapsed = max(time.time() - started, 0.1)
        self.stats["message"] = (
            f"Bulk CSV: {seen:,} rows scanned; {len(selected):,} candidate "
            f"agreements; {kept:,} projects kept; {title_gated:,} "
            f"description-only matches deferred; {failed:,} failed; "
            f"{skipped_no_key:,} rows without an identifier; {elapsed / 60:.1f} min. "
            "Amendments collapsed to the latest; non-cyber agreements skipped."
        )
        self.stats["status_override"] = "success" if kept else "partial"

    def _persist_bulk(self, repo: Repository, record: dict, result, existing_awards: dict) -> None:
        grant_id = record["agreement_number"] or record["ref_number"]
        existing = _lookup_award(existing_awards, grant_id)

        if existing and existing.project_id:
            project_id = existing.project_id
            project = repo.s.get(Project, project_id)
            if project is not None:
                if len(record["description"] or "") > len(project.description or ""):
                    project.description = record["description"]
                if not project.title_en and record["title"]:
                    project.title_en = record["title"]
                if not project.start_date and record["start"]:
                    project.start_date = record["start"]
                if record["evidence_level"] < (project.verification_level or "C"):
                    project.verification_level = record["evidence_level"]
                if record["status"]:
                    project.status = record["status"]
                if record["record_url"]:
                    project.project_url = record["record_url"]
            repo.upsert_classification(project_id, result)
        else:
            identity = f"gc_grants:{record['owner_org']}:{grant_id or record['ref_number']}"
            title = record["title"] or record["description"][:300] or "Untitled agreement"
            project_id = repo.upsert_project(
                identity,
                title,
                title_original=title,
                description=record["description"],
                main_research_area=record["program"] or record["department"],
                start_date=record["start"],
                end_date=record["end"],
                status=record["status"],
                project_url=record["record_url"],
                source_id=self.source_id,
                verification_level=record["evidence_level"],
                confidence=95.0,
                notes=record["notes"],
            )
            repo.upsert_classification(project_id, result)

        if record["recipient"]:
            institution_id = repo.get_or_create_institution(
                record["recipient"],
                province=record["province"] or None,
                country=record["country"] or "Canada",
                institution_type=_institution_type("", record["recipient"]),
                source_id=self.source_id,
            )
            repo.link_project_institution(
                project_id, institution_id, "recipient",
                confidence=95.0, source_id=self.source_id,
            )

        if existing:
            existing.project_id = existing.project_id or project_id
            existing.agency = record["department"] or existing.agency or "Government of Canada"
            existing.program = record["program"] or existing.program
            if record["amount"] is not None:
                existing.amount = record["amount"]
                existing.amount_cad = record["amount"]
            existing.currency = "CAD"
            existing.amount_type = "agreement_value"
            existing.fiscal_year = record["fiscal_year"] or existing.fiscal_year
            existing.award_year = record["fiscal_year"] or existing.award_year
            existing.start_date = record["start"] or existing.start_date
            existing.end_date = record["end"] or existing.end_date
            existing.grant_identifier = grant_id or existing.grant_identifier
            existing.competition_identifier = record["ref_number"] or existing.competition_identifier
            existing.source_url = record["record_url"] or existing.source_url
            existing.evidence_level = record["evidence_level"]
        elif record["amount"] is not None:
            repo.upsert_award(
                project_id=project_id,
                agency=record["department"] or "Government of Canada",
                agency_source_id=self.source_id,
                program=record["program"] or "Proactive disclosure",
                amount=record["amount"],
                currency="CAD",
                amount_cad=record["amount"],
                award_year=record["fiscal_year"],
                fiscal_year=record["fiscal_year"],
                start_date=record["start"],
                end_date=record["end"],
                amount_type="agreement_value",
                grant_identifier=grant_id,
                competition_identifier=record["ref_number"],
                source_url=record["record_url"],
                source_id=self.source_id,
                evidence_level=record["evidence_level"],
                confidence=95.0,
                component_key=record["component_key"],
                award_key=f"gc_bulk:{record['owner_org']}:{grant_id or record['ref_number']}",
                update_amount=True,
            )

        repo.add_evidence(
            "project", project_id, source_id=self.source_id,
            source_url=record["record_url"],
            evidence_type="proactive_disclosure_bulk", confidence=95.0,
        )


class GovernmentScraper(GCGrantsScraper):
    """Backwards-compatible alias used by the source registry."""

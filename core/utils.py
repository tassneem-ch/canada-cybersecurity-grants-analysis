"""Text, hashing and parsing utilities used across collectors and processing."""
from __future__ import annotations

import hashlib
import html
import re
import unicodedata
from datetime import date, datetime
from decimal import Decimal, InvalidOperation

WHITESPACE_RE = re.compile(r"\s+")
TAG_RE = re.compile(r"<[^>]+>")


def stable_id(prefix: str, *parts: object, length: int = 16) -> str:
    raw = "\x1f".join("" if p is None else str(p) for p in parts)
    digest = hashlib.sha1(raw.encode("utf-8")).hexdigest()[:length]
    return f"{prefix}_{digest}"


def sha256_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha256_text(text: str) -> str:
    return hashlib.sha256(text.encode("utf-8")).hexdigest()


def strip_html(value: str | None) -> str:
    if not value:
        return ""
    text = TAG_RE.sub(" ", value)
    text = html.unescape(text)
    return WHITESPACE_RE.sub(" ", text).strip()


def clean_text(value: object, max_len: int | None = None) -> str | None:
    if value is None:
        return None
    text = str(value)
    text = text.replace("\u00ad", "").replace("\u200b", "")
    text = text.replace("\r", " ").replace("\n", " ")
    text = WHITESPACE_RE.sub(" ", text).strip()
    if not text or text.lower() in {"n/a", "na", "none", "null", "-", "not available", "non disponible"}:
        return None
    if max_len:
        text = text[:max_len]
    return text


def normalize_text(value: str | None) -> str:
    """Lowercase, strip accents and punctuation. Keeps a searchable copy, never replaces originals."""
    if not value:
        return ""
    text = unicodedata.normalize("NFKD", str(value))
    text = "".join(ch for ch in text if not unicodedata.combining(ch))
    text = text.lower()
    text = re.sub(r"[^a-z0-9àâçéèêëîïôûùüÿñæœ]+", " ", text)
    return WHITESPACE_RE.sub(" ", text).strip()


_FOLD_TABLE = str.maketrans(
    "àâäáãåçéèêëíìîïñóòôöõúùûüýÿæœ",
    "aaaaaaceeeeiiiinooooouuuuyyae",
)
_PUNCT_RE = re.compile(r"[^a-z0-9]+")


def fast_fold(value: str | None) -> str:
    """Cheap accent/punctuation folding for high-volume candidate filtering."""
    if not value:
        return ""
    return _PUNCT_RE.sub(" ", str(value).lower().translate(_FOLD_TABLE)).strip()


def fold_accents(value: str | None) -> str:
    """Lowercase and fold accents only (no punctuation stripping).

    Used by the bulk prefilter, where a full punctuation regex would dominate
    the cost of scanning millions of rows.
    """
    if not value:
        return ""
    return str(value).lower().translate(_FOLD_TABLE)


def split_name(full_name: str | None) -> tuple[str | None, str | None]:
    """Best-effort split supporting 'Last, First', 'First Last' and French particles."""
    name = clean_text(full_name)
    if not name:
        return None, None
    if "," in name:
        last, first = name.split(",", 1)
        return clean_text(first), clean_text(last)
    parts = name.split()
    if len(parts) == 1:
        return parts[0], None
    particles = {"de", "du", "des", "la", "le", "van", "von", "der", "da", "di", "del"}
    # assume western order: first ... last
    first = parts[0]
    last_parts = parts[1:]
    while len(last_parts) > 1 and last_parts[0].lower() in particles:
        last_parts.pop(0)
    return first, " ".join(last_parts)


def parse_amount(value: object) -> Decimal | None:
    """Parse currency-like strings without assuming undisclosed == 0."""
    if value is None or isinstance(value, bool):
        return None
    if isinstance(value, (int, float, Decimal)):
        try:
            d = Decimal(str(value))
            return d if d.is_finite() else None
        except InvalidOperation:
            return None
    text = str(value).strip()
    if not text or text.lower() in {"n/a", "na", "none", "null", "-", "not disclosed", "confidential", "non disponible"}:
        return None
    negative = text.startswith("(") and text.endswith(")")
    text = re.sub(r"[^\d,.\-]", "", text)
    if not text:
        return None
    # handle 1.234.567 (European) and 1,234,567
    if text.count(",") > 1 and text.count(".") == 0:
        text = text.replace(",", "")
    elif text.count(".") > 1 and text.count(",") == 0:
        text = text.replace(".", "")
    text = text.replace(",", "")
    try:
        d = Decimal(text)
    except InvalidOperation:
        return None
    if negative:
        d = -abs(d)
    return d


def parse_date(value: object) -> date | None:
    if value is None:
        return None
    if isinstance(value, datetime):
        return value.date()
    if isinstance(value, date):
        return value
    text = str(value).strip()
    if not text or text.lower() in {"n/a", "none", "null", "not available"}:
        return None
    text = text.replace("/", "-").replace(".", "-")
    text = re.sub(r"\s+", " ", text)
    for fmt in (
        "%Y-%m-%d", "%d-%m-%Y", "%m-%d-%Y", "%Y-%m", "%d %B %Y", "%B %d, %Y",
        "%d %b %Y", "%b %d, %Y", "%Y", "%d-%m-%y", "%m/%d/%Y",
    ):
        try:
            dt = datetime.strptime(text, fmt)
            if fmt == "%Y":
                return date(dt.year, 1, 1)
            return dt.date()
        except ValueError:
            continue
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", text)
    if m:
        try:
            return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            return None
    m = re.search(r"(19|20)\d{2}", text)
    if m:
        return date(int(m.group(0)), 1, 1)
    return None


def fiscal_year_from_date(d: date | None) -> int | None:
    """Canadian federal fiscal year ends March 31."""
    if not d:
        return None
    return d.year + 1 if d.month >= 4 else d.year


_FR_STOPWORDS = {
    "le", "la", "les", "des", "du", "de", "et", "en", "pour", "dans", "sur",
    "avec", "par", "une", "un", "ce", "cette", "ces", "est", "sont", "aux",
    "au", "d", "l", "se", "son", "sa", "ses", "leur", "leurs", "nous", "vous",
    "recherche", "projet", "sécurité", "systemes", "systèmes", "données",
}
_EN_STOPWORDS = {
    "the", "of", "and", "for", "in", "on", "with", "by", "a", "an", "this",
    "these", "is", "are", "to", "from", "at", "as", "using", "research",
    "project", "security", "data", "systems", "system", "new", "based",
}


def guess_language(text: str | None) -> str | None:
    """Cheap EN/FR detection used only to label already-provided titles."""
    if not text:
        return None
    folded = normalize_text(text)
    tokens = folded.split()
    if not tokens:
        return None
    fr = sum(1 for t in tokens if t in _FR_STOPWORDS)
    en = sum(1 for t in tokens if t in _EN_STOPWORDS)
    accented = sum(1 for ch in text if ch in "àâäçéèêëîïôöùûüÿœæ")
    if accented >= 2:
        fr += 1
    if fr == en:
        return None
    return "fr" if fr > en else "en"


def truncate(value: str | None, n: int) -> str | None:
    if not value:
        return value
    return value if len(value) <= n else value[: n - 1] + "…"

from datetime import date
from decimal import Decimal

from core.utils import fast_fold, normalize_text, parse_amount, parse_date, stable_id


def test_parse_amount_formats():
    assert parse_amount("$1,234,567.89") == Decimal("1234567.89")
    assert parse_amount("1 234 567 $") == Decimal("1234567")
    assert parse_amount("(1,000)") == Decimal("-1000")
    assert parse_amount("") is None
    assert parse_amount("not disclosed") is None
    assert parse_amount("0") == Decimal("0")


def test_parse_date_formats():
    assert parse_date("2024-03-31") == date(2024, 3, 31)
    assert parse_date("2024/03/31") == date(2024, 3, 31)
    assert parse_date("31/03/2024") == date(2024, 3, 31)
    assert parse_date("") is None


def test_stable_id_is_deterministic():
    assert stable_id("prj", "abc") == stable_id("prj", "abc")
    assert stable_id("prj", "abc") != stable_id("prj", "abd")


def test_normalisation_handles_accents_and_whitespace():
    assert fast_fold("Cybersécurité  Réseaux") == "cybersecurite reseaux"
    assert normalize_text("  A   Title!  ") == "a title"


def test_undisclosed_amount_is_not_zero():
    assert parse_amount("S.O.") is None
    assert parse_amount("Undisclosed") is None

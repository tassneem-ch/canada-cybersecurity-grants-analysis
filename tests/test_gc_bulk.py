from datetime import date

from sqlalchemy import select

from core.utils import fold_accents
from database.models import Award, Institution, Project, ProjectInstitution
from processing.classification import get_classifier
from scrapers.government_scraper import (
    GCGrantsScraper,
    _bulk_key,
    _bulk_prefilter,
    _bulk_record,
    _bulk_title_match,
    _bulk_title_ok,
    _is_placeholder_title,
    _country,
    _existing_award_map,
    _fiscal_year_from_ref,
    _first_text,
    _select_bulk_rows,
)


def _row(**overrides):
    row = {
        "owner_org": "ised-isde",
        "owner_org_title": "Innovation, Science and Economic Development Canada | ...",
        "agreement_number": "A-001",
        "ref_number": "199-2019-2020-Q4- CSGC16725277",
        "amendment_number": "0",
        "agreement_title_en": "Cybersecurity network defence",
        "description_en": "Research on cyber threat detection.",
        "prog_name_en": "Cyber Security Program",
        "prog_purpose_en": "",
        "expected_results_en": "",
        "additional_information_en": "",
        "coverage": "",
        "agreement_value": "1000.0",
        "agreement_start_date": "2020-03-24",
        "agreement_end_date": "2021-03-29",
        "recipient_legal_name": "Carleton University",
        "recipient_province": "ON",
        "recipient_country": "CA",
    }
    row.update(overrides)
    return row


def test_fiscal_year_from_reference():
    assert _fiscal_year_from_ref("199-2019-2020-Q4- CSGC16725277") == 2019
    assert _fiscal_year_from_ref("001-2024-2025-Q1-00001") == 2024
    assert _fiscal_year_from_ref("not-a-reference") is None


def test_bilingual_and_country_helpers():
    assert _first_text("English name|Nom francais") == "English name"
    assert _first_text(None, "", "Fallback") == "Fallback"
    assert _country("CA") == "Canada"
    assert _country("US") == "US"
    assert _country(None) == ""


def test_bulk_key_prefers_agreement_number():
    assert _bulk_key(_row()) == ("ised isde", "a 001")


def test_bulk_record_uses_latest_amendment_amount_and_match_title():
    match = _row(agreement_title_en="Cybersecurity network defence", agreement_value="1000")
    latest = _row(amendment_number="2", agreement_title_en="Termination", agreement_value="1500")
    record = _bulk_record(match, latest)

    assert record["title"] == "Cybersecurity network defence"
    assert record["amount"] == 1500
    assert record["fiscal_year"] == 2019
    assert record["start"] == date(2020, 3, 24)
    assert record["province"] == "ON"
    assert record["country"] == "Canada"
    assert record["evidence_level"] == "A"
    assert record["component_key"].startswith("bulk:")


def test_select_bulk_rows_collapses_amendments_and_filters_years():
    original = _row()
    amendment = _row(amendment_number="1", agreement_value="1500",
                     agreement_title_en="Updated description without the keyword",
                     description_en="Revised terms.", prog_name_en="")
    unrelated = _row(owner_org="other", agreement_number="B-002",
                     agreement_title_en="Unrelated project", description_en="No match",
                     prog_name_en="")
    next_year = _row(ref_number="199-2020-2021-Q1-X", agreement_number="C-003",
                     agreement_title_en="Cyber project next year")

    classifier = get_classifier()
    assert _bulk_prefilter("Cybersecurity network defence")
    assert _bulk_prefilter("Ransomware detection using machine learning")
    assert _bulk_prefilter("Privacy-preserving federated learning")
    assert not _bulk_prefilter("Road pavement study")
    assert not _bulk_prefilter(
        "Encouraging Power Boating Safety for Adults and Children/Youth through "
        "Research, Education, and Awareness"
    )
    assert not _bulk_prefilter("York Region 2SLGBTQ+ Community Action Plan")
    assert not _bulk_prefilter(
        "Pathways to combating anti-2SLGBTQI+ online hate and embracing safe "
        "digital literacy"
    )
    assert _bulk_title_match("Cybersecurity network defence")
    assert _bulk_title_match("Ransomware detection using machine learning")
    assert _bulk_title_match("Privacy-preserving federated learning")
    assert not _bulk_title_match(
        "Agreement for the Modification of Essential Access Control Infrastructure"
    )
    assert not _bulk_title_match("Building Blocks Project (old Project Tarjama)")
    assert not _bulk_title_match("York Region 2SLGBTQ+ Community Action Plan")
    assert not _bulk_title_match(
        "Clinical prediction models for critically ill pregnant women: "
        "MEOWS and CIPHER"
    )
    assert not _bulk_title_match("Trojan Sports Society")
    assert not _bulk_title_match(
        "Eastern Oilseed Development for Future Supply Chain Security, "
        "Sustainability and Profitability"
    )
    assert not _bulk_title_match(
        "Grant to Non-RCMP Candidates attending the Canadian Police College "
        "(CPC) courses"
    )
    assert not _bulk_title_match(
        "Emergency Support to the Haiti National Police - Multidonor Basket Fund"
    )
    assert not _bulk_title_match(
        "A Trojan-Horse Approach to the Development of Compostable Latex Medical Gloves"
    )
    assert _bulk_title_match(
        "Free-space high-dimensional quantum communication equipment investment"
    )
    assert _bulk_title_match("IDENTOS Digital Identity technology contribution")
    assert _is_placeholder_title("515446")
    assert not _is_placeholder_title("Cybersecurity network defence")

    class _Result:
        def __init__(self, status, score, category):
            self.verification_status = status
            self.relevance_score = score
            self.main_category = category

    assert _bulk_title_ok(
        "515788", _Result("auto_accepted", 9.5, "software_app_security")
    )
    assert not _bulk_title_ok(
        "212106", _Result("auto_accepted", 9.5, "privacy_data_protection")
    )
    assert not _bulk_title_ok(
        "515788", _Result("pending_review", 12.0, "software_app_security")
    )
    assert _bulk_title_ok(
        "Cybersecurity network defence", _Result("pending_review", 0.0, None)
    )
    assert fold_accents("Sécurité des réseaux") == "securite des reseaux"

    selected, seen, skipped = _select_bulk_rows(
        [original, amendment, unrelated, next_year],
        classifier,
        years={2019},
    )
    assert seen == 4
    assert skipped == 0
    assert len(selected) == 1
    entry = selected[("ised isde", "a 001")]
    assert entry["latest"]["agreement_value"] == "1500"
    assert entry["match"] is original


def test_select_bulk_rows_respects_max_rows_and_missing_keys():
    rows = [{"owner_org": "x", "agreement_number": "", "ref_number": ""},
            _row(), _row(agreement_number="A-002")]
    selected, seen, skipped = _select_bulk_rows(rows, get_classifier(), max_rows=2)
    assert seen == 2
    assert skipped == 1
    assert len(selected) == 1


def _classification():
    return {
        "main_category": "network_security",
        "secondary_categories": [],
        "matched_keywords": ["cyber"],
        "relevance_score": 6.0,
        "method": "test",
        "verification_status": "auto_accepted",
    }


def test_persist_bulk_reuses_existing_award_and_updates_amount(repo):
    scraper = GCGrantsScraper(mode="bulk")
    record = _bulk_record(_row(), _row())
    scraper._persist_bulk(repo, record, _classification(), {})
    repo.s.commit()

    project = repo.s.execute(select(Project)).scalars().first()
    award = repo.s.execute(select(Award)).scalars().first()
    assert project is not None
    assert award.amount == 1000
    assert award.amount_type == "agreement_value"
    assert award.fiscal_year == 2019
    assert award.grant_identifier == "A-001"
    assert award.component_key.startswith("bulk:")

    institution = repo.s.execute(select(Institution)).scalars().first()
    assert institution.province == "ON"
    assert institution.country == "Canada"
    assert repo.s.execute(select(ProjectInstitution)).scalars().first() is not None

    # A re-run with an amended total must update the same award, not add one.
    existing = _existing_award_map(repo)
    second = _bulk_record(_row(), _row(amendment_number="1", agreement_value="1500"))
    scraper._persist_bulk(repo, second, _classification(), existing)
    repo.s.commit()

    awards = repo.s.execute(select(Award)).scalars().all()
    assert len(awards) == 1
    assert awards[0].amount == 1500
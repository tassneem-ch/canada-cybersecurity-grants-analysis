from decimal import Decimal

from analysis.summary import preferred_awards


def _project(repo, identity):
    return repo.upsert_project(identity, "Network security for critical infrastructure",
                               source_id="nserc", verification_level="A")


def _award(repo, project_id, amount, amount_type, year=2023, key="A-1"):
    return repo.upsert_award(
        project_id=project_id, agency="Test Agency", agency_source_id="nserc",
        program="Test Program", amount=amount, currency="CAD", award_year=year,
        fiscal_year=year, amount_type=amount_type, source_id="nserc",
        grant_identifier=key, component_key=f"{amount_type}:{year}",
    )


def test_totals_win_over_payments_and_are_not_double_counted(repo):
    project = _project(repo, "nserc:summary-1")
    _award(repo, project, Decimal("100"), "payment")
    _award(repo, project, Decimal("1000"), "total")
    repo.s.commit()

    selected = preferred_awards(repo)
    assert len(selected) == 1
    assert selected[0].amount_type == "total"
    assert selected[0].amount == Decimal("1000")


def test_agreement_value_is_a_total_and_is_included(repo):
    project = _project(repo, "gc_grants:summary-2")
    _award(repo, project, Decimal("250000"), "agreement_value", key="GC-1")
    repo.s.commit()

    selected = preferred_awards(repo)
    assert len(selected) == 1
    assert selected[0].amount_type == "agreement_value"


def test_undisclosed_awards_are_excluded_not_zero(repo):
    project = _project(repo, "nserc:summary-3")
    _award(repo, project, None, "payment")
    repo.s.commit()

    assert preferred_awards(repo) == []


def test_nserc_expenditure_is_a_payment_type(repo):
    """NSERC publishes annual expenditures; they must feed totals when no total exists."""
    project = _project(repo, "nserc:summary-4")
    _award(repo, project, Decimal("75"), "expenditure")
    repo.s.commit()

    selected = preferred_awards(repo)
    assert len(selected) == 1
    assert selected[0].amount_type == "expenditure"


def test_component_key_is_persisted(repo):
    project = _project(repo, "nserc:summary-5")
    repo.upsert_award(
        project_id=project, agency="Test Agency", agency_source_id="nserc",
        program="Test Program", amount=Decimal("10"), currency="CAD",
        award_year=2024, fiscal_year=2024, amount_type="expenditure",
        component_key="inst:2", grant_identifier="A-2", source_id="nserc",
    )
    repo.s.commit()

    selected = preferred_awards(repo)
    assert selected[0].component_key == "inst:2"

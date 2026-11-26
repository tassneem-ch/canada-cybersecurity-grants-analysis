import pandas as pd
import pytest

from analysis import queries


@pytest.fixture()
def dataset(repo):
    u1 = repo.get_or_create_institution(
        "Example University North", province="Ontario", institution_type="university"
    )
    u2 = repo.get_or_create_institution(
        "Example University South", province="Quebec", institution_type="university"
    )
    r1 = repo.upsert_researcher("Alice Example", institution_id=u1, verification_level="A")
    r2 = repo.upsert_researcher("Bob Example", institution_id=u2, verification_level="A")

    p1 = repo.upsert_project("nserc:p1", "Network security", source_id="nserc", verification_level="A")
    p2 = repo.upsert_project("sshrc:p2", "Privacy policy", source_id="sshrc", verification_level="A")
    p3 = repo.upsert_project("cihr:p3", "Privacy engineering", source_id="cihr", verification_level="A")
    p4 = repo.upsert_project("nserc:p4", "AI security", source_id="nserc", verification_level="A")
    p5 = repo.upsert_project("frq:p5", "Derived label project", source_id="frq", verification_level="B")

    def award(project_id, agency, source_id, amount, amount_type, year, key):
        repo.upsert_award(
            project_id=project_id,
            agency=agency,
            agency_source_id=source_id,
            program="Test",
            amount=amount,
            currency="CAD",
            fiscal_year=year,
            award_year=year,
            amount_type=amount_type,
            source_id=source_id,
            grant_identifier=key,
            component_key=f"{amount_type}:{year}:{key}",
            evidence_level="B" if source_id == "frq" else "A",
        )

    award(p1, "NSERC", "nserc", 1000, "total", 2020, "N1")
    award(p2, "SSHRC", "sshrc", 500, "payment", 2021, "S1")
    award(p3, "CIHR", "cihr", 2000, "total", 2021, "C1")
    award(p4, "NSERC", "nserc", 300, "total", 2022, "N2")
    award(p4, "CIHR", "cihr", 200, "total", 2022, "C2")
    award(p5, "FRQ", "frq", 1000, "total", 2023, "F1")

    repo.upsert_classification(p1, {"main_category": "network_security", "method": "keyword"})
    repo.upsert_classification(p2, {"main_category": "privacy", "method": "keyword"})
    repo.upsert_classification(p3, {"main_category": "privacy", "method": "keyword"})
    repo.upsert_classification(p4, {"main_category": "ai_security", "method": "keyword"})
    repo.upsert_classification(p5, {"main_category": "privacy", "method": "derived"})

    repo.link_project_institution(p1, u1)
    repo.link_project_institution(p2, u1)
    repo.link_project_institution(p2, u2)
    repo.link_project_institution(p3, u2)
    repo.link_project_institution(p4, u1)
    repo.link_project_institution(p5, u1)

    repo.link_researcher_project(r1, p1, "Principal Investigator", is_pi=True)
    repo.link_researcher_project(r1, p2, "Principal Investigator", is_pi=True)
    repo.link_researcher_project(r2, p2, "Principal Investigator", is_pi=True)
    repo.link_researcher_project(r2, p3, "Principal Investigator", is_pi=True)
    repo.link_researcher_project(r1, p4, "Principal Investigator", is_pi=True)
    repo.link_researcher_project(r1, p5, "Principal Investigator", is_pi=True)

    repo.s.commit()
    return repo


def test_dataset_summary_separates_evidence_levels(dataset):
    summary = queries.dataset_summary(dataset)
    assert summary["projects"] == 5
    assert summary["preferred_total_cad"] == 5000
    assert summary["level_a_total_cad"] == 4000
    assert summary["level_b_total_cad"] == 1000
    assert summary["earliest_year"] == 2020
    assert summary["latest_year"] == 2023


def test_funding_by_year_defaults_to_level_a(dataset):
    frame = queries.funding_by_year(dataset)
    assert list(frame["Fiscal_Year"]) == [2020, 2021, 2022]
    assert list(frame["Amount_CAD"]) == [1000, 2500, 500]
    assert frame["Amount_CAD"].sum() == 4000


def test_funding_by_year_can_include_level_b(dataset):
    frame = queries.funding_by_year(dataset, level_a_only=False)
    assert frame["Amount_CAD"].sum() == 5000
    assert frame.loc[frame["Fiscal_Year"] == 2023, "Amount_CAD"].iloc[0] == 1000


def test_funding_by_funder(dataset):
    frame = queries.funding_by_funder(dataset)
    amounts = dict(zip(frame["Source_ID"], frame["Amount_CAD"]))
    assert amounts == {"nserc": 1300, "cihr": 2200, "sshrc": 500}
    assert frame["Amount_CAD"].sum() == 4000


def test_funding_by_amount_type_keeps_types_separate(dataset):
    frame = queries.funding_by_amount_type(dataset)
    amounts = dict(zip(frame["Amount_Type"], frame["Amount_CAD"]))
    assert amounts == {"total": 3500, "payment": 500}


def test_funding_by_category(dataset):
    frame = queries.funding_by_category(dataset)
    amounts = dict(zip(frame["Category"], frame["Amount_CAD"]))
    assert amounts == {"network_security": 1000, "privacy": 2500, "ai_security": 500}


def test_category_trends(dataset):
    frame = queries.category_trends(dataset)
    privacy_2021 = frame[
        (frame["Category"] == "privacy") & (frame["Fiscal_Year"] == 2021)
    ]
    assert privacy_2021["Amount_CAD"].iloc[0] == 2500


def test_funding_by_institution_splits_multi_institution_projects(dataset):
    frame = queries.funding_by_institution(dataset)
    amounts = dict(zip(frame["Institution"], frame["Amount_CAD"]))
    assert amounts["Example University North"] == 1750
    assert amounts["Example University South"] == 2250
    assert frame["Amount_CAD"].sum() == 4000


def test_normalize_province_variants():
    assert queries.normalize_province("ON") == "Ontario"
    assert queries.normalize_province("Qu?bec") == "Quebec"
    assert queries.normalize_province("Québec") == "Quebec"
    assert queries.normalize_province("Ontario", country="Canada") == "Ontario"
    assert queries.normalize_province("CA", country="United States") == "Outside Canada"
    assert queries.normalize_province(None) == "Unknown"


def test_funding_by_province(dataset):
    frame = queries.funding_by_province(dataset)
    amounts = dict(zip(frame["Province"], frame["Amount_CAD"]))
    assert amounts == {"Ontario": 1750, "Quebec": 2250}


def test_top_researchers_splits_multi_pi_projects(dataset):
    frame = queries.top_researchers(dataset)
    amounts = dict(zip(frame["Name"], frame["Amount_CAD"]))
    assert amounts["Alice Example"] == 1750
    assert amounts["Bob Example"] == 2250
    assert frame["Amount_CAD"].sum() == 4000


def test_collaboration_edges(dataset):
    frame = queries.collaboration_edges(dataset)
    assert len(frame) == 1
    assert frame["Projects"].iloc[0] == 1
    assert frame["Amount_CAD"].iloc[0] == 250


def test_cofunding_finds_multi_funder_project(dataset):
    frame = queries.cofunding(dataset)
    assert len(frame) == 1
    assert frame["Funder_Count"].iloc[0] == 2
    assert frame["Amount_CAD"].iloc[0] == 500


def test_coverage_by_source(dataset):
    frame = queries.coverage_by_source(dataset)
    nserc = frame[frame["Source_ID"] == "nserc"].iloc[0]
    assert nserc["Projects"] == 2
    assert nserc["Amount_CAD"] == 1300


def test_missingness_reports_no_missing_award_amounts(dataset):
    frame = queries.missingness(dataset)
    row = frame[frame["Field"] == "Award amount missing"].iloc[0]
    assert row["Missing"] == 0

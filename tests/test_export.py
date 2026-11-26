import openpyxl

from export.excel_export import ExcelExporter
from processing.classification import get_classifier


def test_workbook_has_ten_required_sheets(repo, tmp_path):
    project = repo.upsert_project("nserc:test-1", "Secure networks for critical infrastructure",
                                  source_id="nserc", verification_level="A", confidence=95)
    institution = repo.get_or_create_institution("University of Toronto", province="ON")
    repo.link_project_institution(project, institution, "host")
    researcher = repo.upsert_researcher("Ada Lovelace", institution_id=institution,
                                        source_id="nserc", verification_level="A")
    repo.link_researcher_project(researcher, project, "Principal Investigator", is_pi=True,
                                 source_id="nserc")
    repo.upsert_award(project_id=project, agency="NSERC", agency_source_id="nserc",
                      program="Test Program",
                      amount=50000, currency="CAD", award_year=2024, fiscal_year=2024,
                      amount_type="total", source_id="nserc", evidence_level="A")
    repo.upsert_classification(project, get_classifier().classify(
        "Secure networks for critical infrastructure", None,
        "network security; critical infrastructure"))
    repo.s.commit()

    path = ExcelExporter(repo).export(tmp_path / "workbook.xlsx")
    wb = openpyxl.load_workbook(path, read_only=True)
    expected = ["Projects", "Researchers", "Awards", "Institutions", "Partnerships",
                "Funding_Summary", "Sources", "Data_Dictionary", "Collection_Coverage",
                "Unverified_Records"]
    assert wb.sheetnames == expected
    assert wb["Projects"].max_row >= 2
    assert wb["Data_Dictionary"].max_row > 5
    wb.close()

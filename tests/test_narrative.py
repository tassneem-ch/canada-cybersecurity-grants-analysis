from decimal import Decimal

from analysis.narrative import AnalysisReport


def test_analysis_report_writes_markdown_and_tables(repo, tmp_path):
    project = repo.upsert_project(
        "nserc:analysis-1",
        "Network security for critical infrastructure",
        source_id="nserc",
        verification_level="A",
    )
    repo.upsert_award(
        project_id=project,
        agency="NSERC",
        agency_source_id="nserc",
        program="Test",
        amount=Decimal("1000"),
        currency="CAD",
        fiscal_year=2020,
        award_year=2020,
        amount_type="total",
        source_id="nserc",
        grant_identifier="N-1",
        component_key="total:2020",
    )
    repo.s.commit()

    output_dir = tmp_path / "analysis"
    report_path = tmp_path / "ANALYSIS_REPORT.md"
    written = AnalysisReport(repo).generate(output_dir=output_dir, report_path=report_path)

    assert report_path in written
    text = report_path.read_text(encoding="utf-8")
    assert "# Canadian Cybersecurity Research Funding" in text
    assert "Headline metrics" in text
    assert "1,000.00" in text
    assert (output_dir / "funding_by_year.csv").exists()
    assert (output_dir / "missingness.csv").exists()

from sqlalchemy import select

from database.models import Project
from processing.dedup import Deduplicator


def _project(repo, identity, title, source="nserc"):
    return repo.upsert_project(identity, title, source_id=source, verification_level="A",
                               confidence=95.0)


def _award(repo, project_id, grant, year=2023):
    return repo.upsert_award(project_id=project_id, agency="Test Agency",
                             agency_source_id="nserc", program="Test Program",
                             amount=100000, currency="CAD",
                             award_year=year, fiscal_year=year, grant_identifier=grant,
                             amount_type="total", source_id="nserc")


def test_identical_titles_are_auto_merged(repo):
    a = _project(repo, "nserc:1", "Secure 5G Network Slicing for Critical Infrastructure")
    b = _project(repo, "nserc:2", "Secure 5G network slicing for critical infrastructure")
    _award(repo, a, "GRANT-1")
    _award(repo, b, "GRANT-1")
    repo.s.commit()

    stats = Deduplicator(repo).run()
    repo.s.commit()

    assert stats["project_merged"] >= 1
    remaining = repo.s.execute(select(Project)).scalars().all()
    assert len(remaining) == 1
    assert remaining[0].dedup_group


def test_different_projects_are_not_merged(repo):
    _project(repo, "nserc:3", "Post-quantum cryptography for satellite links")
    _project(repo, "nserc:4", "Ransomware detection in hospital networks")
    repo.s.commit()

    stats = Deduplicator(repo).run()
    repo.s.commit()

    assert stats["project_merged"] == 0


def test_same_researcher_name_and_institution_is_merged(repo):
    from core.utils import normalize_text
    from database.models import Researcher

    institution = repo.get_or_create_institution("University of Waterloo", province="ON")
    # Simulate the same person arriving from two funders before deduplication:
    # distinct source-specific identifiers, identical name and institution.
    a = "res_nserc_alice"
    b = "res_sshrc_alice"
    for researcher_id, source in ((a, "nserc"), (b, "sshrc")):
        repo.s.add(Researcher(
            researcher_id=researcher_id, full_name="Alice Smith",
            name_normalized=normalize_text("Alice Smith"),
            first_name="Alice", last_name="Smith",
            institution_id=institution, source_id=source, dedup_group=researcher_id,
        ))
    project = _project(repo, "nserc:5", "Intrusion detection for industrial control systems")
    repo.link_researcher_project(a, project, "Principal Investigator", is_pi=True, source_id="nserc")
    repo.link_researcher_project(b, project, "Co-Investigator", is_co=True, source_id="sshrc")
    repo.s.commit()

    stats = Deduplicator(repo).run()
    repo.s.commit()

    assert stats["researcher_merged"] >= 1


def test_researcher_merge_handles_duplicate_pi_links(repo):
    """Merging must remove conflicting role links before deleting the parent row.

    The same person can be listed as PI twice (for example "D'Eon, Greg" and
    "DEon, Greg"), which collides with the unique (researcher, project, role)
    constraint.  The merge has to delete the redundant link and still satisfy
    the foreign key on researchers.
    """
    from core.utils import normalize_text
    from database.models import Researcher

    institution = repo.get_or_create_institution("University of New Brunswick",
                                                 province="NB")
    a = "res_greg_1"
    b = "res_greg_2"
    for researcher_id, name in ((a, "D'Eon, Greg"), (b, "DEon, Greg")):
        repo.s.add(Researcher(
            researcher_id=researcher_id, full_name=name,
            name_normalized=normalize_text(name), last_name="D'Eon",
            orcid="0000-0002-1825-0097",
            institution_id=institution, source_id="nserc", dedup_group=researcher_id,
        ))
    project = _project(repo, "nserc:6",
                       "Securing cryptography against side channel attacks")
    repo.link_researcher_project(a, project, "Principal Investigator", is_pi=True,
                                 source_id="nserc")
    repo.link_researcher_project(b, project, "Principal Investigator", is_pi=True,
                                 source_id="nserc")
    repo.s.commit()

    stats = Deduplicator(repo).run()
    repo.s.commit()

    assert stats["researcher_merged"] >= 1
    from database.models import ResearcherProject
    links = repo.s.execute(
        select(ResearcherProject).where(ResearcherProject.project_id == project)).scalars().all()
    assert len(links) == 1

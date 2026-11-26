from analysis.reports import ReportGenerator
from core.utils import normalize_text
from database.models import Researcher
from scrapers.discovery import (
    _institution_matches,
    _name_key,
    discovery_source_ids,
    enrich_researchers,
)


_COUNTER = {"n": 0}


def _researcher(repo, name, institution_id=None, orcid=None):
    from database.models import Researcher
    _COUNTER["n"] += 1
    researcher_id = f"res_test_{_COUNTER['n']}"
    repo.s.add(Researcher(
        researcher_id=researcher_id, full_name=name,
        name_normalized=normalize_text(name), institution_id=institution_id,
        orcid=orcid, source_id="nserc", dedup_group=researcher_id,
    ))
    repo.s.flush()
    return researcher_id


def test_enrich_researchers_uses_unique_name_and_institution(repo):
    unb = repo.get_or_create_institution("University of New Brunswick", province="NB")
    waterloo = repo.get_or_create_institution("University of Waterloo", province="ON")
    target = _researcher(repo, "Greg D'Eon", unb)
    other = _researcher(repo, "Greg D'Eon", waterloo)
    repo.s.commit()

    enriched = enrich_researchers(repo, [{
        "name": "Greg D'Eon",
        "orcid": "0000-0002-1825-0097",
        "profile_url": "https://openalex.org/A123",
        "institutions": ["University of New Brunswick"],
    }])
    repo.s.commit()

    assert enriched == 1
    assert repo.s.get(Researcher, target).orcid == "0000-0002-1825-0097"
    assert repo.s.get(Researcher, target).profile_url == "https://openalex.org/A123"
    assert repo.s.get(Researcher, other).orcid is None


def test_enrich_researchers_skips_ambiguous_name_without_institution(repo):
    _researcher(repo, "Alex Smith")
    _researcher(repo, "Alex Smith")
    repo.s.commit()

    enriched = enrich_researchers(repo, [{
        "name": "Alex Smith", "orcid": None,
        "profile_url": "https://openalex.org/A999", "institutions": [],
    }])
    assert enriched == 0


def test_name_key_is_order_insensitive():
    assert _name_key("D'Eon, Greg") == _name_key("Greg D'Eon")
    assert _name_key("Greg D'Eon") == "d eon greg"


def test_institution_matching_is_tolerant_of_variants():
    assert _institution_matches("University of New Brunswick",
                                ["UNB", "University of New Brunswick"])
    assert not _institution_matches("University of Waterloo", ["University of Toronto"])


def test_discovery_sources_exclude_funding_collectors():
    ids = discovery_source_ids()
    assert "openalex" in ids and "cfi" in ids
    for funding in ("nserc", "sshrc", "cihr", "frq", "ncc", "csin", "gc_grants"):
        assert funding not in ids


def test_collector_implementation_check():
    assert ReportGenerator._collector_implemented("scrapers.discovery") == "yes"
    assert ReportGenerator._collector_implemented("scrapers.not_a_real_module") == "no"
    assert ReportGenerator._collector_implemented(None) == "no"

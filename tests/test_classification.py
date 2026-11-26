from processing.classification import get_classifier


def test_english_cybersecurity_project_is_relevant():
    result = get_classifier().classify(
        "Zero-trust network security for critical infrastructure",
        "We design intrusion detection and post-quantum cryptography for power grids.",
        "cybersecurity; zero trust; cryptography",
    )
    assert result.is_relevant
    assert result.main_category in {"network_security", "critical_infrastructure", "post_quantum"}
    assert result.relevance_score >= 3


def test_french_project_is_relevant():
    result = get_classifier().classify(
        "Cybersécurité des réseaux électriques",
        None,
        "cybersécurité, sécurité informatique, vulnérabilité",
    )
    assert result.is_relevant
    assert "cybersecurite" in " ".join(result.matched_keywords)


def test_unrelated_biodiversity_project_is_rejected():
    result = get_classifier().classify(
        "DNA barcoding and forensic analysis of boreal biodiversity",
        "Species identification using mitochondrial markers.",
        "biodiversity; taxonomy; DNA",
    )
    assert not result.is_relevant


def test_generic_machine_learning_alone_is_not_enough():
    result = get_classifier().classify(
        "Machine learning for supply chain forecasting",
        "A regression model for inventory optimisation.",
        "machine learning; forecasting",
    )
    assert not result.is_relevant

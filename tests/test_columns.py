from scrapers.columns import ColumnMap


def test_frq_headers_with_spaces_and_typos_resolve():
    columns = ColumnMap([
        "Fonds", "Cofinancement", "Annee_financire", "Debut_financemnet", "Titulaire",
        "Dossier", "Etablissement", "Pays_etablissement", "Province_etablissement",
        "Programme", "Programme_volet", "Objet_de_recherche 1", "Objet_de_recherche 2",
        "Champs_d_application_1", "Mots_cles", "Montant_recherche", "Frais_indirects",
        "Montant_total",
    ])
    assert "record_key" in columns
    assert "applicant_name" in columns
    assert "fiscal_year" in columns
    assert "start_period" in columns
    assert "research_object_1" in columns
    assert "research_object_2" in columns
    assert "program_stream" in columns
    assert "keywords" in columns
    assert "amount_indirect" in columns


def test_sshrc_old_headers_resolve():
    columns = ColumnMap([
        "cle", "Name-Nom", "role", "AwardAmount", "FiscalYear-Exercice financier",
        "Institution", "ProvinceEN", "Competition_Year", "Title", "Keywords",
        "ProgramNameEN", "DisciplineEN", "MainDisciplineEN", "Area_of_ResearchEN",
    ])
    assert "record_key" in columns
    assert "applicant_name" in columns
    assert "title" in columns
    assert "amount" in columns
    assert "discipline" in columns
    assert "area_of_research" in columns

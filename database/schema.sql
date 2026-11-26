-- Canadian Cybersecurity Research Funding Database
-- PostgreSQL 13+ schema generated from database/models.py
-- Runtime default is SQLite; set DATABASE_URL=postgresql+psycopg2://... to use this schema.
-- All tables are normalised: projects are never stored as one flat row.

BEGIN;


CREATE TABLE cybersecurity_categories (
	category_key VARCHAR(80) NOT NULL, 
	label_en VARCHAR(200) NOT NULL, 
	label_fr VARCHAR(200), 
	description TEXT, 
	taxonomy_version VARCHAR(20) NOT NULL, 
	PRIMARY KEY (category_key)
);

CREATE TABLE dedup_matches (
	id SERIAL NOT NULL, 
	entity_type VARCHAR(40) NOT NULL, 
	entity_a VARCHAR(64) NOT NULL, 
	entity_b VARCHAR(64) NOT NULL, 
	score NUMERIC(5, 2) NOT NULL, 
	decision VARCHAR(30) NOT NULL, 
	evidence TEXT, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id)
);

CREATE INDEX ix_dedup_matches_entity_type ON dedup_matches (entity_type);

CREATE INDEX ix_dedup_matches_entity_b ON dedup_matches (entity_b);

CREATE INDEX ix_dedup_matches_entity_a ON dedup_matches (entity_a);

CREATE TABLE fx_rates (
	id SERIAL NOT NULL, 
	currency VARCHAR(8) NOT NULL, 
	rate_date DATE NOT NULL, 
	cad_rate NUMERIC(14, 8) NOT NULL, 
	source VARCHAR(300), 
	PRIMARY KEY (id), 
	CONSTRAINT uq_fx UNIQUE (currency, rate_date)
);

CREATE TABLE institutions (
	institution_id VARCHAR(64) NOT NULL, 
	name VARCHAR(400) NOT NULL, 
	name_fr VARCHAR(400), 
	aliases JSON, 
	province VARCHAR(80), 
	city VARCHAR(120), 
	country VARCHAR(60) NOT NULL, 
	website VARCHAR(1000), 
	institution_type VARCHAR(80), 
	source_id VARCHAR(64), 
	created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (institution_id)
);

CREATE INDEX ix_institutions_province ON institutions (province);

CREATE INDEX ix_institutions_name ON institutions (name);

CREATE TABLE projects (
	project_id VARCHAR(64) NOT NULL, 
	title VARCHAR(1500) NOT NULL, 
	title_normalized VARCHAR(1500), 
	title_original VARCHAR(1500), 
	title_en VARCHAR(1500), 
	title_fr VARCHAR(1500), 
	abstract TEXT, 
	description TEXT, 
	main_research_area VARCHAR(300), 
	start_date DATE, 
	end_date DATE, 
	status VARCHAR(60), 
	project_url VARCHAR(2000), 
	source_id VARCHAR(64), 
	first_seen TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	last_seen TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	verification_level VARCHAR(4), 
	confidence NUMERIC(5, 2), 
	dedup_group VARCHAR(64), 
	notes TEXT, 
	raw_id VARCHAR(64), 
	created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (project_id)
);

CREATE INDEX ix_projects_verification_level ON projects (verification_level);

CREATE INDEX ix_projects_source_id ON projects (source_id);

CREATE INDEX ix_projects_title ON projects (title);

CREATE INDEX ix_projects_status ON projects (status);

CREATE INDEX ix_projects_dedup_group ON projects (dedup_group);

CREATE INDEX ix_projects_title_normalized ON projects (title_normalized);

CREATE TABLE record_evidence (
	evidence_id VARCHAR(64) NOT NULL, 
	entity_type VARCHAR(60) NOT NULL, 
	entity_id VARCHAR(64) NOT NULL, 
	source_id VARCHAR(64), 
	source_url VARCHAR(2000), 
	evidence_type VARCHAR(80), 
	retrieved_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	raw_id VARCHAR(64), 
	confidence NUMERIC(5, 2), 
	notes TEXT, 
	PRIMARY KEY (evidence_id)
);

CREATE INDEX ix_record_evidence_source_id ON record_evidence (source_id);

CREATE INDEX ix_record_evidence_entity_id ON record_evidence (entity_id);

CREATE INDEX ix_record_evidence_entity_type ON record_evidence (entity_type);

CREATE TABLE review_queue (
	id SERIAL NOT NULL, 
	entity_type VARCHAR(40) NOT NULL, 
	entity_id VARCHAR(64) NOT NULL, 
	reason VARCHAR(300), 
	status VARCHAR(30) NOT NULL, 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id)
);

CREATE TABLE sources (
	source_id VARCHAR(64) NOT NULL, 
	group_code VARCHAR(16) NOT NULL, 
	group_label VARCHAR(255), 
	name VARCHAR(400) NOT NULL, 
	name_fr VARCHAR(400), 
	acronym VARCHAR(80), 
	website VARCHAR(1000), 
	access_method VARCHAR(120), 
	status VARCHAR(40), 
	earliest_year INTEGER, 
	latest_year INTEGER, 
	collector VARCHAR(255), 
	evidence_level VARCHAR(4), 
	limitations TEXT, 
	notes TEXT, 
	created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (source_id)
);

CREATE INDEX ix_sources_status ON sources (status);

CREATE INDEX ix_sources_group_code ON sources (group_code);

CREATE TABLE awards (
	award_id VARCHAR(64) NOT NULL, 
	project_id VARCHAR(64), 
	agency VARCHAR(300) NOT NULL, 
	agency_source_id VARCHAR(64), 
	program VARCHAR(500), 
	amount NUMERIC(18, 2), 
	currency VARCHAR(8), 
	amount_cad NUMERIC(18, 2), 
	exchange_rate NUMERIC(12, 6), 
	exchange_rate_date DATE, 
	award_year INTEGER, 
	fiscal_year INTEGER, 
	start_date DATE, 
	end_date DATE, 
	award_status VARCHAR(60), 
	amount_type VARCHAR(80), 
	component_key VARCHAR(200), 
	grant_identifier VARCHAR(200), 
	competition_identifier VARCHAR(200), 
	source_url VARCHAR(2000), 
	source_id VARCHAR(64), 
	evidence_level VARCHAR(4), 
	confidence NUMERIC(5, 2), 
	created_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	updated_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (award_id), 
	FOREIGN KEY(project_id) REFERENCES projects (project_id), 
	FOREIGN KEY(source_id) REFERENCES sources (source_id)
);

CREATE INDEX ix_awards_award_year ON awards (award_year);

CREATE INDEX ix_awards_amount_type ON awards (amount_type);

CREATE INDEX ix_award_natural ON awards (agency_source_id, grant_identifier, fiscal_year, amount_type);

CREATE INDEX ix_awards_project_id ON awards (project_id);

CREATE INDEX ix_award_agency_year ON awards (agency, award_year);

CREATE INDEX ix_awards_source_id ON awards (source_id);

CREATE INDEX ix_awards_grant_identifier ON awards (grant_identifier);

CREATE INDEX ix_awards_agency_source_id ON awards (agency_source_id);

CREATE INDEX ix_awards_fiscal_year ON awards (fiscal_year);

CREATE INDEX ix_awards_agency ON awards (agency);

CREATE INDEX ix_awards_evidence_level ON awards (evidence_level);

CREATE TABLE collection_runs (
	run_id VARCHAR(64) NOT NULL, 
	source_id VARCHAR(64) NOT NULL, 
	mode VARCHAR(40) NOT NULL, 
	started_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	finished_at TIMESTAMP WITHOUT TIME ZONE, 
	status VARCHAR(30) NOT NULL, 
	records_seen INTEGER NOT NULL, 
	records_kept INTEGER NOT NULL, 
	records_failed INTEGER NOT NULL, 
	assets_downloaded INTEGER NOT NULL, 
	message TEXT, 
	error TEXT, 
	PRIMARY KEY (run_id), 
	FOREIGN KEY(source_id) REFERENCES sources (source_id)
);

CREATE INDEX ix_collection_runs_mode ON collection_runs (mode);

CREATE INDEX ix_collection_runs_source_id ON collection_runs (source_id);

CREATE TABLE departments (
	department_id VARCHAR(64) NOT NULL, 
	institution_id VARCHAR(64) NOT NULL, 
	name VARCHAR(400) NOT NULL, 
	name_fr VARCHAR(400), 
	url VARCHAR(1000), 
	PRIMARY KEY (department_id), 
	CONSTRAINT uq_department UNIQUE (institution_id, name), 
	FOREIGN KEY(institution_id) REFERENCES institutions (institution_id)
);

CREATE INDEX ix_departments_institution_id ON departments (institution_id);

CREATE TABLE ingest_state (
	id SERIAL NOT NULL, 
	source_id VARCHAR(64) NOT NULL, 
	asset_key VARCHAR(500) NOT NULL, 
	content_hash VARCHAR(64), 
	status VARCHAR(30) NOT NULL, 
	rows_seen INTEGER NOT NULL, 
	rows_kept INTEGER NOT NULL, 
	processed_at TIMESTAMP WITHOUT TIME ZONE, 
	message TEXT, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_ingest_asset UNIQUE (source_id, asset_key), 
	FOREIGN KEY(source_id) REFERENCES sources (source_id)
);

CREATE INDEX ix_ingest_state_source_id ON ingest_state (source_id);

CREATE TABLE partnerships (
	partnership_id VARCHAR(64) NOT NULL, 
	partner_name VARCHAR(500) NOT NULL, 
	partner_type VARCHAR(120), 
	project_id VARCHAR(64), 
	relationship_type VARCHAR(120), 
	contribution_amount NUMERIC(18, 2), 
	currency VARCHAR(8), 
	contribution_status VARCHAR(80), 
	source_url VARCHAR(2000), 
	source_id VARCHAR(64), 
	announcement_date DATE, 
	duration VARCHAR(200), 
	description TEXT, 
	evidence_level VARCHAR(4), 
	PRIMARY KEY (partnership_id), 
	FOREIGN KEY(project_id) REFERENCES projects (project_id)
);

CREATE INDEX ix_partnerships_project_id ON partnerships (project_id);

CREATE INDEX ix_partnerships_source_id ON partnerships (source_id);

CREATE INDEX ix_partnerships_partner_name ON partnerships (partner_name);

CREATE TABLE project_classifications (
	id SERIAL NOT NULL, 
	project_id VARCHAR(64) NOT NULL, 
	main_category VARCHAR(80), 
	secondary_categories JSON, 
	matched_keywords JSON, 
	relevance_score NUMERIC(6, 2), 
	classification_method VARCHAR(60), 
	verification_status VARCHAR(40), 
	taxonomy_version VARCHAR(20) NOT NULL, 
	classified_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	PRIMARY KEY (id), 
	CONSTRAINT uq_project_classification UNIQUE (project_id, taxonomy_version), 
	FOREIGN KEY(project_id) REFERENCES projects (project_id)
);

CREATE INDEX ix_project_classifications_verification_status ON project_classifications (verification_status);

CREATE INDEX ix_project_classifications_main_category ON project_classifications (main_category);

CREATE INDEX ix_project_classifications_project_id ON project_classifications (project_id);

CREATE INDEX ix_project_classifications_relevance_score ON project_classifications (relevance_score);

CREATE TABLE project_institution_relationships (
	id SERIAL NOT NULL, 
	project_id VARCHAR(64) NOT NULL, 
	institution_id VARCHAR(64) NOT NULL, 
	relationship_type VARCHAR(80), 
	confidence NUMERIC(5, 2), 
	source_id VARCHAR(64), 
	PRIMARY KEY (id), 
	CONSTRAINT uq_project_institution UNIQUE (project_id, institution_id), 
	FOREIGN KEY(project_id) REFERENCES projects (project_id), 
	FOREIGN KEY(institution_id) REFERENCES institutions (institution_id)
);

CREATE INDEX ix_project_institution_relationships_project_id ON project_institution_relationships (project_id);

CREATE INDEX ix_project_institution_relationships_institution_id ON project_institution_relationships (institution_id);

CREATE TABLE raw_records (
	raw_id VARCHAR(64) NOT NULL, 
	source_id VARCHAR(64) NOT NULL, 
	source_url VARCHAR(2000), 
	record_locator VARCHAR(500), 
	retrieved_at TIMESTAMP WITHOUT TIME ZONE NOT NULL, 
	content_hash VARCHAR(64), 
	payload JSON, 
	evidence_type VARCHAR(80), 
	PRIMARY KEY (raw_id), 
	FOREIGN KEY(source_id) REFERENCES sources (source_id)
);

CREATE INDEX ix_raw_records_source_id ON raw_records (source_id);

CREATE INDEX ix_raw_records_content_hash ON raw_records (content_hash);

CREATE TABLE research_centres (
	centre_id VARCHAR(64) NOT NULL, 
	institution_id VARCHAR(64), 
	name VARCHAR(400) NOT NULL, 
	name_fr VARCHAR(400), 
	url VARCHAR(1000), 
	description TEXT, 
	focus VARCHAR(400), 
	PRIMARY KEY (centre_id), 
	FOREIGN KEY(institution_id) REFERENCES institutions (institution_id)
);

CREATE INDEX ix_research_centres_name ON research_centres (name);

CREATE INDEX ix_research_centres_institution_id ON research_centres (institution_id);

CREATE TABLE researchers (
	researcher_id VARCHAR(64) NOT NULL, 
	full_name VARCHAR(400) NOT NULL, 
	name_normalized VARCHAR(400), 
	first_name VARCHAR(200), 
	last_name VARCHAR(200), 
	name_fr VARCHAR(400), 
	academic_title VARCHAR(300), 
	department VARCHAR(300), 
	institution_id VARCHAR(64), 
	orcid VARCHAR(30), 
	profile_url VARCHAR(1000), 
	research_interests TEXT, 
	centre_id VARCHAR(64), 
	public_email VARCHAR(300), 
	source_id VARCHAR(64), 
	verification_level VARCHAR(4), 
	confidence NUMERIC(5, 2), 
	dedup_group VARCHAR(64), 
	created_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
	updated_at TIMESTAMP WITHOUT TIME ZONE DEFAULT now() NOT NULL, 
	PRIMARY KEY (researcher_id), 
	FOREIGN KEY(institution_id) REFERENCES institutions (institution_id), 
	FOREIGN KEY(centre_id) REFERENCES research_centres (centre_id)
);

CREATE INDEX ix_researchers_name_normalized ON researchers (name_normalized);

CREATE INDEX ix_researchers_dedup_group ON researchers (dedup_group);

CREATE INDEX ix_researchers_last_name ON researchers (last_name);

CREATE INDEX ix_researchers_orcid ON researchers (orcid);

CREATE INDEX ix_researchers_full_name ON researchers (full_name);

CREATE INDEX ix_researchers_institution_id ON researchers (institution_id);

CREATE TABLE researcher_project_relationships (
	id SERIAL NOT NULL, 
	researcher_id VARCHAR(64) NOT NULL, 
	project_id VARCHAR(64) NOT NULL, 
	role VARCHAR(120) NOT NULL, 
	is_pi BOOLEAN NOT NULL, 
	is_co_investigator BOOLEAN NOT NULL, 
	role_evidence TEXT, 
	confidence NUMERIC(5, 2), 
	source_id VARCHAR(64), 
	PRIMARY KEY (id), 
	CONSTRAINT uq_researcher_project UNIQUE (researcher_id, project_id, role), 
	FOREIGN KEY(researcher_id) REFERENCES researchers (researcher_id), 
	FOREIGN KEY(project_id) REFERENCES projects (project_id)
);

CREATE INDEX ix_researcher_project_relationships_is_pi ON researcher_project_relationships (is_pi);

CREATE INDEX ix_researcher_project_relationships_project_id ON researcher_project_relationships (project_id);

CREATE INDEX ix_researcher_project_relationships_researcher_id ON researcher_project_relationships (researcher_id);


COMMIT;

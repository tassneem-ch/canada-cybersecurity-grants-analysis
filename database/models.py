"""SQLAlchemy models. Portable between SQLite (default) and PostgreSQL."""
from __future__ import annotations

from datetime import date, datetime

from sqlalchemy import (
    Boolean,
    Date,
    DateTime,
    ForeignKey,
    Index,
    Integer,
    JSON,
    Numeric,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, relationship


class Base(DeclarativeBase):
    pass


class TimestampMixin:
    created_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now())
    updated_at: Mapped[datetime] = mapped_column(DateTime, server_default=func.now(), onupdate=func.now())


class Source(Base, TimestampMixin):
    __tablename__ = "sources"
    source_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    group_code: Mapped[str] = mapped_column(String(16), index=True)
    group_label: Mapped[str | None] = mapped_column(String(255))
    name: Mapped[str] = mapped_column(String(400))
    name_fr: Mapped[str | None] = mapped_column(String(400))
    acronym: Mapped[str | None] = mapped_column(String(80))
    website: Mapped[str | None] = mapped_column(String(1000))
    access_method: Mapped[str | None] = mapped_column(String(120))
    status: Mapped[str | None] = mapped_column(String(40), index=True)
    earliest_year: Mapped[int | None] = mapped_column(Integer)
    latest_year: Mapped[int | None] = mapped_column(Integer)
    collector: Mapped[str | None] = mapped_column(String(255))
    evidence_level: Mapped[str | None] = mapped_column(String(4))
    limitations: Mapped[str | None] = mapped_column(Text)
    notes: Mapped[str | None] = mapped_column(Text)

    awards: Mapped[list["Award"]] = relationship(back_populates="source")


class CollectionRun(Base):
    __tablename__ = "collection_runs"
    run_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    source_id: Mapped[str] = mapped_column(ForeignKey("sources.source_id"), index=True)
    mode: Mapped[str] = mapped_column(String(40), index=True)
    started_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    finished_at: Mapped[datetime | None] = mapped_column(DateTime)
    status: Mapped[str] = mapped_column(String(30), default="running")
    records_seen: Mapped[int] = mapped_column(Integer, default=0)
    records_kept: Mapped[int] = mapped_column(Integer, default=0)
    records_failed: Mapped[int] = mapped_column(Integer, default=0)
    assets_downloaded: Mapped[int] = mapped_column(Integer, default=0)
    message: Mapped[str | None] = mapped_column(Text)
    error: Mapped[str | None] = mapped_column(Text)


class IngestState(Base):
    """Tracks processed source assets so interrupted/full runs can resume."""
    __tablename__ = "ingest_state"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    source_id: Mapped[str] = mapped_column(ForeignKey("sources.source_id"), index=True)
    asset_key: Mapped[str] = mapped_column(String(500))
    content_hash: Mapped[str | None] = mapped_column(String(64))
    status: Mapped[str] = mapped_column(String(30), default="pending")
    rows_seen: Mapped[int] = mapped_column(Integer, default=0)
    rows_kept: Mapped[int] = mapped_column(Integer, default=0)
    processed_at: Mapped[datetime | None] = mapped_column(DateTime)
    message: Mapped[str | None] = mapped_column(Text)
    __table_args__ = (UniqueConstraint("source_id", "asset_key", name="uq_ingest_asset"),)


class RawRecord(Base):
    __tablename__ = "raw_records"
    raw_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    source_id: Mapped[str] = mapped_column(ForeignKey("sources.source_id"), index=True)
    source_url: Mapped[str | None] = mapped_column(String(2000))
    record_locator: Mapped[str | None] = mapped_column(String(500))
    retrieved_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    content_hash: Mapped[str | None] = mapped_column(String(64), index=True)
    payload: Mapped[dict | None] = mapped_column(JSON)
    evidence_type: Mapped[str | None] = mapped_column(String(80))


class Institution(Base, TimestampMixin):
    __tablename__ = "institutions"
    institution_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    name: Mapped[str] = mapped_column(String(400), index=True)
    name_fr: Mapped[str | None] = mapped_column(String(400))
    aliases: Mapped[list | None] = mapped_column(JSON)
    province: Mapped[str | None] = mapped_column(String(80), index=True)
    city: Mapped[str | None] = mapped_column(String(120))
    country: Mapped[str] = mapped_column(String(60), default="Canada")
    website: Mapped[str | None] = mapped_column(String(1000))
    institution_type: Mapped[str | None] = mapped_column(String(80))
    source_id: Mapped[str | None] = mapped_column(String(64))


class Department(Base):
    __tablename__ = "departments"
    department_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    institution_id: Mapped[str] = mapped_column(ForeignKey("institutions.institution_id"), index=True)
    name: Mapped[str] = mapped_column(String(400))
    name_fr: Mapped[str | None] = mapped_column(String(400))
    url: Mapped[str | None] = mapped_column(String(1000))
    __table_args__ = (UniqueConstraint("institution_id", "name", name="uq_department"),)


class ResearchCentre(Base):
    __tablename__ = "research_centres"
    centre_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    institution_id: Mapped[str | None] = mapped_column(ForeignKey("institutions.institution_id"), index=True)
    name: Mapped[str] = mapped_column(String(400), index=True)
    name_fr: Mapped[str | None] = mapped_column(String(400))
    url: Mapped[str | None] = mapped_column(String(1000))
    description: Mapped[str | None] = mapped_column(Text)
    focus: Mapped[str | None] = mapped_column(String(400))


class Researcher(Base, TimestampMixin):
    __tablename__ = "researchers"
    researcher_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    full_name: Mapped[str] = mapped_column(String(400), index=True)
    name_normalized: Mapped[str | None] = mapped_column(String(400), index=True)
    first_name: Mapped[str | None] = mapped_column(String(200))
    last_name: Mapped[str | None] = mapped_column(String(200), index=True)
    name_fr: Mapped[str | None] = mapped_column(String(400))
    academic_title: Mapped[str | None] = mapped_column(String(300))
    department: Mapped[str | None] = mapped_column(String(300))
    institution_id: Mapped[str | None] = mapped_column(ForeignKey("institutions.institution_id"), index=True)
    orcid: Mapped[str | None] = mapped_column(String(30), index=True)
    profile_url: Mapped[str | None] = mapped_column(String(1000))
    research_interests: Mapped[str | None] = mapped_column(Text)
    centre_id: Mapped[str | None] = mapped_column(ForeignKey("research_centres.centre_id"))
    public_email: Mapped[str | None] = mapped_column(String(300))
    source_id: Mapped[str | None] = mapped_column(String(64))
    verification_level: Mapped[str | None] = mapped_column(String(4), default="C")
    confidence: Mapped[float | None] = mapped_column(Numeric(5, 2))
    dedup_group: Mapped[str | None] = mapped_column(String(64), index=True)


class Project(Base, TimestampMixin):
    __tablename__ = "projects"
    project_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    title: Mapped[str] = mapped_column(String(1500), index=True)
    title_normalized: Mapped[str | None] = mapped_column(String(1500), index=True)
    title_original: Mapped[str | None] = mapped_column(String(1500))
    title_en: Mapped[str | None] = mapped_column(String(1500))
    title_fr: Mapped[str | None] = mapped_column(String(1500))
    abstract: Mapped[str | None] = mapped_column(Text)
    description: Mapped[str | None] = mapped_column(Text)
    main_research_area: Mapped[str | None] = mapped_column(String(300))
    start_date: Mapped[date | None] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)
    status: Mapped[str | None] = mapped_column(String(60), index=True)
    project_url: Mapped[str | None] = mapped_column(String(2000))
    source_id: Mapped[str | None] = mapped_column(String(64), index=True)
    first_seen: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    last_seen: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    verification_level: Mapped[str | None] = mapped_column(String(4), default="C", index=True)
    confidence: Mapped[float | None] = mapped_column(Numeric(5, 2))
    dedup_group: Mapped[str | None] = mapped_column(String(64), index=True)
    notes: Mapped[str | None] = mapped_column(Text)
    raw_id: Mapped[str | None] = mapped_column(String(64))


class Award(Base):
    __tablename__ = "awards"
    award_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    project_id: Mapped[str | None] = mapped_column(ForeignKey("projects.project_id"), index=True)
    agency: Mapped[str] = mapped_column(String(300), index=True)
    agency_source_id: Mapped[str | None] = mapped_column(String(64), index=True)
    program: Mapped[str | None] = mapped_column(String(500))
    amount: Mapped[float | None] = mapped_column(Numeric(18, 2))
    currency: Mapped[str | None] = mapped_column(String(8))
    amount_cad: Mapped[float | None] = mapped_column(Numeric(18, 2))
    exchange_rate: Mapped[float | None] = mapped_column(Numeric(12, 6))
    exchange_rate_date: Mapped[date | None] = mapped_column(Date)
    award_year: Mapped[int | None] = mapped_column(Integer, index=True)
    fiscal_year: Mapped[int | None] = mapped_column(Integer, index=True)
    start_date: Mapped[date | None] = mapped_column(Date)
    end_date: Mapped[date | None] = mapped_column(Date)
    award_status: Mapped[str | None] = mapped_column(String(60))
    amount_type: Mapped[str | None] = mapped_column(String(80), index=True)
    component_key: Mapped[str | None] = mapped_column(String(200))
    grant_identifier: Mapped[str | None] = mapped_column(String(200), index=True)
    competition_identifier: Mapped[str | None] = mapped_column(String(200))
    source_url: Mapped[str | None] = mapped_column(String(2000))
    source_id: Mapped[str | None] = mapped_column(ForeignKey("sources.source_id"), index=True)
    evidence_level: Mapped[str | None] = mapped_column(String(4), default="A", index=True)
    confidence: Mapped[float | None] = mapped_column(Numeric(5, 2))
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    updated_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow, onupdate=datetime.utcnow)
    source: Mapped[Source | None] = relationship(back_populates="awards")
    __table_args__ = (
        Index("ix_award_natural", "agency_source_id", "grant_identifier", "fiscal_year", "amount_type"),
        Index("ix_award_agency_year", "agency", "award_year"),
    )


class Partnership(Base):
    __tablename__ = "partnerships"
    partnership_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    partner_name: Mapped[str] = mapped_column(String(500), index=True)
    partner_type: Mapped[str | None] = mapped_column(String(120))
    project_id: Mapped[str | None] = mapped_column(ForeignKey("projects.project_id"), index=True)
    relationship_type: Mapped[str | None] = mapped_column(String(120))
    contribution_amount: Mapped[float | None] = mapped_column(Numeric(18, 2))
    currency: Mapped[str | None] = mapped_column(String(8))
    contribution_status: Mapped[str | None] = mapped_column(String(80))
    source_url: Mapped[str | None] = mapped_column(String(2000))
    source_id: Mapped[str | None] = mapped_column(String(64), index=True)
    announcement_date: Mapped[date | None] = mapped_column(Date)
    duration: Mapped[str | None] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    evidence_level: Mapped[str | None] = mapped_column(String(4), default="C")


class ResearcherProject(Base):
    __tablename__ = "researcher_project_relationships"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    researcher_id: Mapped[str] = mapped_column(ForeignKey("researchers.researcher_id"), index=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.project_id"), index=True)
    role: Mapped[str] = mapped_column(String(120))
    is_pi: Mapped[bool] = mapped_column(Boolean, default=False, index=True)
    is_co_investigator: Mapped[bool] = mapped_column(Boolean, default=False)
    role_evidence: Mapped[str | None] = mapped_column(Text)
    confidence: Mapped[float | None] = mapped_column(Numeric(5, 2))
    source_id: Mapped[str | None] = mapped_column(String(64))
    __table_args__ = (UniqueConstraint("researcher_id", "project_id", "role", name="uq_researcher_project"),)


class ProjectInstitution(Base):
    __tablename__ = "project_institution_relationships"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.project_id"), index=True)
    institution_id: Mapped[str] = mapped_column(ForeignKey("institutions.institution_id"), index=True)
    relationship_type: Mapped[str | None] = mapped_column(String(80))
    confidence: Mapped[float | None] = mapped_column(Numeric(5, 2))
    source_id: Mapped[str | None] = mapped_column(String(64))
    __table_args__ = (UniqueConstraint("project_id", "institution_id", name="uq_project_institution"),)


class CybersecurityCategory(Base):
    __tablename__ = "cybersecurity_categories"
    category_key: Mapped[str] = mapped_column(String(80), primary_key=True)
    label_en: Mapped[str] = mapped_column(String(200))
    label_fr: Mapped[str | None] = mapped_column(String(200))
    description: Mapped[str | None] = mapped_column(Text)
    taxonomy_version: Mapped[str] = mapped_column(String(20), default="1.0")


class ProjectClassification(Base):
    __tablename__ = "project_classifications"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    project_id: Mapped[str] = mapped_column(ForeignKey("projects.project_id"), index=True)
    main_category: Mapped[str | None] = mapped_column(String(80), index=True)
    secondary_categories: Mapped[list | None] = mapped_column(JSON)
    matched_keywords: Mapped[list | None] = mapped_column(JSON)
    relevance_score: Mapped[float | None] = mapped_column(Numeric(6, 2), index=True)
    classification_method: Mapped[str | None] = mapped_column(String(60))
    verification_status: Mapped[str | None] = mapped_column(String(40), index=True)
    taxonomy_version: Mapped[str] = mapped_column(String(20), default="1.0")
    classified_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    __table_args__ = (UniqueConstraint("project_id", "taxonomy_version", name="uq_project_classification"),)


class RecordEvidence(Base):
    __tablename__ = "record_evidence"
    evidence_id: Mapped[str] = mapped_column(String(64), primary_key=True)
    entity_type: Mapped[str] = mapped_column(String(60), index=True)
    entity_id: Mapped[str] = mapped_column(String(64), index=True)
    source_id: Mapped[str | None] = mapped_column(String(64), index=True)
    source_url: Mapped[str | None] = mapped_column(String(2000))
    evidence_type: Mapped[str | None] = mapped_column(String(80))
    retrieved_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)
    raw_id: Mapped[str | None] = mapped_column(String(64))
    confidence: Mapped[float | None] = mapped_column(Numeric(5, 2))
    notes: Mapped[str | None] = mapped_column(Text)


class DedupMatch(Base):
    __tablename__ = "dedup_matches"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    entity_type: Mapped[str] = mapped_column(String(40), index=True)
    entity_a: Mapped[str] = mapped_column(String(64), index=True)
    entity_b: Mapped[str] = mapped_column(String(64), index=True)
    score: Mapped[float] = mapped_column(Numeric(5, 2))
    decision: Mapped[str] = mapped_column(String(30))
    evidence: Mapped[str | None] = mapped_column(Text)
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class ReviewQueue(Base):
    __tablename__ = "review_queue"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    entity_type: Mapped[str] = mapped_column(String(40))
    entity_id: Mapped[str] = mapped_column(String(64))
    reason: Mapped[str | None] = mapped_column(String(300))
    status: Mapped[str] = mapped_column(String(30), default="pending")
    created_at: Mapped[datetime] = mapped_column(DateTime, default=datetime.utcnow)


class FxRate(Base):
    __tablename__ = "fx_rates"
    id: Mapped[int] = mapped_column(Integer, primary_key=True, autoincrement=True)
    currency: Mapped[str] = mapped_column(String(8))
    rate_date: Mapped[date] = mapped_column(Date)
    cad_rate: Mapped[float] = mapped_column(Numeric(14, 8))
    source: Mapped[str | None] = mapped_column(String(300))
    __table_args__ = (UniqueConstraint("currency", "rate_date", name="uq_fx"),)

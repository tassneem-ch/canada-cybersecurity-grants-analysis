"""Cyber Security Innovation Network (CSIN) attribution collector.

CSIN is the federal program under which the National Cybersecurity Consortium
awards its research, training and commercialisation projects.  There is no
standalone CSIN project database: the authoritative project list is the NCC
funded-project directory.

Rather than duplicating NCC projects (which would inflate project and funding
counts), this collector records CSIN program attribution as evidence on every
NCC project.  The NCC records remain the single source of award values.
"""
from __future__ import annotations

from sqlalchemy import select

from database.models import Project
from database.repository import Repository
from scrapers.base import BaseScraper

CSIN_URL = "https://ncc-cnc.ca/"
NOTE = ("CSIN attribution: the Cyber Security Innovation Network is the federal "
        "program under which the National Cybersecurity Consortium awards "
        "projects; award values are recorded on the NCC project record.")


class CSINScraper(BaseScraper):
    source_id = "csin"

    def collect(self, repo: Repository) -> None:
        projects = list(repo.s.execute(
            select(Project).where(Project.source_id == "ncc")).scalars())
        if not projects:
            raise RuntimeError("No NCC projects found; run the NCC collector first")
        for project in projects:
            repo.add_evidence(
                "project", project.project_id, source_id=self.source_id,
                source_url=project.project_url or CSIN_URL,
                evidence_type="program_attribution", confidence=90.0, notes=NOTE,
            )
            self.note_seen()
            self.note_kept()
        self.stats["assets"] = len(projects)
        self.stats["message"] = ("CSIN has no separate project database; attribution "
                                 "recorded on NCC projects without duplicating them")

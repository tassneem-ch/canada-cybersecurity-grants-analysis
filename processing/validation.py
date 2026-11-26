"""Validation, evidence grading and quality checks.

Verification levels used throughout the workbook:

* ``A`` – official first-party record (funder open data or official project list)
  with an identifiable project/grant and a stated or explicitly undisclosed amount.
* ``B`` – first-party data with a derived or incomplete field (for example FRQ
  project labels, since FRQ does not publish titles).
* ``C`` – third-party discovery records (OpenAlex/ORCID/Crossref) that have not
  been matched to an official award.

Only level A records are used in definitive funding rankings. Unverified records
are exported separately.
"""
from __future__ import annotations

import logging
from collections import Counter

from sqlalchemy import func, select

from database.models import Award, Project, ProjectInstitution, ResearcherProject
from database.repository import Repository

log = logging.getLogger("ccrf.validation")

MAX_REASONABLE_AMOUNT = 1_000_000_000  # CAD; larger values need review


class Validator:
    def __init__(self, repo: Repository):
        self.repo = repo
        self.s = repo.s
        self.issues: Counter = Counter()

    def run(self) -> dict:
        self._grade_projects()
        self._check_awards()
        self._check_projects()
        report = {"issues": dict(self.issues),
                  "projects": self.s.scalar(select(func.count()).select_from(Project)),
                  "awards": self.s.scalar(select(func.count()).select_from(Award))}
        log.info("validation complete %s", report)
        return report

    # ------------------------------------------------------------------
    def _grade_projects(self) -> None:
        projects = list(self.s.execute(select(Project)).scalars())
        award_count = dict(self.s.execute(
            select(Award.project_id, func.count()).group_by(Award.project_id)).all())
        institution_count = dict(self.s.execute(
            select(ProjectInstitution.project_id, func.count())
            .group_by(ProjectInstitution.project_id)).all())
        pi_count = dict(self.s.execute(
            select(ResearcherProject.project_id, func.count())
            .where(ResearcherProject.is_pi.is_(True))
            .group_by(ResearcherProject.project_id)).all())

        for project in projects:
            if project.source_id == "frq":
                level = "B"  # derived label, no published project title
            elif (project.notes or "").lower().startswith(("derived", "label derived")):
                level = "B"
            else:
                level = "A"
            if not award_count.get(project.project_id):
                level = "B" if level == "A" else level
                self.repo.queue_review("project", project.project_id,
                                       "No award amount recorded (amount may be undisclosed).")
                self.issues["project_without_award"] += 1
            if not institution_count.get(project.project_id):
                self.repo.queue_review("project", project.project_id,
                                       "No host institution linked.")
                self.issues["project_without_institution"] += 1
            if not pi_count.get(project.project_id) and project.source_id in {"nserc", "sshrc", "cihr"}:
                self.repo.queue_review("project", project.project_id,
                                       "No principal investigator linked.")
                self.issues["project_without_pi"] += 1
            project.verification_level = level

    # ------------------------------------------------------------------
    def _check_awards(self) -> None:
        rows = self.s.execute(select(Award)).scalars()
        for award in rows:
            amount = float(award.amount) if award.amount is not None else None
            if amount is not None:
                if amount < 0:
                    award.award_status = award.award_status or "review_negative_amount"
                    self.issues["negative_amount"] += 1
                    self.repo.queue_review("award", award.award_id, "Negative award amount.")
                elif amount > MAX_REASONABLE_AMOUNT:
                    award.award_status = award.award_status or "review_large_amount"
                    self.issues["large_amount"] += 1
                    self.repo.queue_review("award", award.award_id,
                                           f"Unusually large amount {amount:,.0f}.")
            if not award.currency:
                award.currency = "CAD"
            if award.currency and award.currency != "CAD" and award.amount_cad is None:
                self.issues["foreign_currency_without_conversion"] += 1
                self.repo.queue_review("award", award.award_id,
                                       f"Foreign currency {award.currency} without CAD conversion.")
            if award.award_year and (award.award_year < 1980 or award.award_year > 2030):
                self.issues["implausible_award_year"] += 1
                self.repo.queue_review("award", award.award_id,
                                       f"Implausible award year {award.award_year}.")
            if award.fiscal_year and (award.fiscal_year < 1980 or award.fiscal_year > 2030):
                self.issues["implausible_fiscal_year"] += 1

    # ------------------------------------------------------------------
    def _check_projects(self) -> None:
        rows = self.s.execute(select(Project)).scalars()
        for project in rows:
            if not (project.title or "").strip():
                self.issues["missing_title"] += 1
                self.repo.queue_review("project", project.project_id, "Missing title.")
            if len(project.title or "") > 1500:
                self.issues["title_truncation"] += 1
                project.title = project.title[:1500]
            if not project.source_id:
                self.issues["missing_source"] += 1

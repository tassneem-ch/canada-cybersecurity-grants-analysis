# Changelog

All notable changes are documented here. The format follows
[Keep a Changelog](https://keepachangelog.com/en/1.1.0/).

## [Unreleased] — Phase 2 analysis

### Added

- `analysis/queries.py`: shared, tested analysis queries (funding by year,
  funder, amount type, category, institution, province and researcher;
  coverage, missingness, co-funding and collaboration).
- `analysis/metrics.py`: HHI, Gini, top-n share, growth, index and CPI-deflation
  helpers.
- `analysis/narrative.py` and the `python main.py analysis` command, which
  regenerate `reports/ANALYSIS_REPORT.md` and `reports/analysis/*.csv`.
- `notebooks/01_coverage_and_quality.ipynb` and
  `notebooks/02_funding_trends.ipynb`.
- Province canonicalisation (`ON` → Ontario, `Qu?bec` → Quebec) and grouping of
  non-Canadian institutions as *Outside Canada*.
- 29 new tests covering metrics, queries and report generation.

### Changed

- Level A/B totals now follow project verification levels, matching the
  published workbook exactly (Level A CAD 1,073,472,752.38; Level B
  CAD 8,744,656.00).
- Coverage tables include all evidence levels by default so collected amounts
  are visible; Level A-only views are opt-in.

### Data snapshot

- OpenAlex enrichment ran successfully with a personal API key: 600 Canadian
  cybersecurity works, 1,477 unique authors and **119 existing researchers**
  enriched with ORCID/profile data. ORCID coverage rose from **18 to 120**
  researchers.
- Funding totals are unchanged: 4,585 projects, 11,970 award records,
  CAD 1,082,217,408.38 preferred total.
- Dedup, validation, audit reports, the ten-sheet workbook, the source
  inventory and the analysis report were regenerated.

## [0.1.0] — 2026-11-26

### Added

- Source registry for groups A–F and ACADEMIC (38 sources) with status,
  access method, coverage and limitations.
- Award-level collectors for NSERC, SSHRC, CIHR, FRQ, NCC, CSIN attribution and
  Government of Canada proactive disclosure (`gc_grants`).
- Discovery-only collectors: research centres, partner inventory,
  OpenAlex/Crossref enrichment and availability probes.
- 24-category bilingual taxonomy and exact-keyword classifier.
- RapidFuzz project/researcher deduplication with auto-merge and review queues.
- Evidence levels A/B/C and a separate unverified-records export.
- SQLAlchemy schema with 19 tables, generated PostgreSQL DDL and migrations.
- Ten-sheet Excel workbook, source inventory and Markdown audit reports.
- CLI: `full`, `incremental`, `single-source`, `discovery`, `classify`,
  `validate`, `dedup`, `export`, `report`, `inventory`, `status`.
- 27 automated tests and GitHub Actions CI.

### Data snapshot

- 4,585 projects, 11,970 award records, 6,057 researchers, 640 institutions,
  2,239 partnerships.
- Preferred-award total: CAD 1,082,217,408.38 (Level A: CAD 1,073,472,752.38).
- Fiscal years 1991–2027.

### Known limitations

- CFI dashboard is Cloudflare-blocked; no CFI awards.
- NRC direct site returns HTTP 403; covered via `gc_grants`.
- ORCID's public API disallows automated access in `robots.txt`.
- OpenAlex shared free budget can be exhausted; set `OPENALEX_API_KEY`.
- FRQ does not publish project titles; labels are derived and Level B.
- Some provincial, industry and university sources publish no award-level data.

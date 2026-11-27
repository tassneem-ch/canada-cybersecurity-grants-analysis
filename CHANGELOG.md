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
- `python main.py gc-bulk`: streams the full 2.4 GB federal proactive-disclosure
  CSV (about 1.38 million rows), filters cyber agreements locally and collapses
  amendments to the latest amendment number. Cached and resumable; the default
  search mode remains for quick incremental runs.
- Aho-Corasick prefilter (`pyahocorasick`) over a **curated cyber-specific
  anchor list** for the bulk CSV. Generic taxonomy terms (`securite`,
  `identity`, `data`, `awareness`, `misinformation`) are not sufficient;
  throughput is about 7,000 rows/s.
- `notebooks/01_coverage_and_quality.ipynb` and
  `notebooks/02_funding_trends.ipynb`.
- Province canonicalisation (`ON` → Ontario, `Qu?bec` → Quebec) and grouping of
  non-Canadian institutions as *Outside Canada*.
- 29 new tests covering metrics, queries and report generation.

### Fixed

- An initial broad bulk run was rolled back after a false-positive audit: it
  included boating-safety, pride-event and misinformation grants because
  generic taxonomy terms scored as cyber-relevant. The loader now requires a
  curated cyber anchor before the full classifier runs.
- Bulk relevance requires a **core cyber anchor in the title**. Numeric or
  placeholder titles are recovered only for a very confident core-technical
  classification. Ambiguous anchors (`cipher`, `trojan horse`, `exploit`,
  `payload`, `supply chain security`) are excluded from title matching. This
  removed physical access-control infrastructure, identity-strategy,
  women's-program, police-training, drug-discovery and oilseed grants.
- Bulk download uses resumable 32 MB range requests, retries each chunk, and
  validates against the server's `Content-Range` total. Connection resets and
  DNS blips no longer restart the transfer, and a partial file is never
  mistaken for a complete one.
### Changed

- Level A/B totals follow project verification levels and were refreshed after
  the federal bulk load: Level A CAD 1,238,905,643.74; Level B
  CAD 8,744,656.00.
- Coverage tables include all evidence levels by default so collected amounts
  are visible; Level A-only views are opt-in.

### Data snapshot

- Projects **4,739**; award records **12,138**; researchers **6,057**;
  institutions **765**; partnerships **2,239**; raw source records **23,046**.
- Preferred-award total **CAD 1,247,650,299.74** (Level A CAD 1,238,905,643.74;
  Level B CAD 8,744,656.00). Fiscal years 1991–2027.
- Federal proactive disclosure after the bulk load: **417 projects / 460 award
  records / CAD 362,023,174**, up from 263 / 292 / CAD 196,590,283.
- OpenAlex enrichment: 600 Canadian cybersecurity works, 1,477 authors and
  **119 existing researchers** enriched; ORCID coverage **120**.
- Dedup merged **827 projects** and **40 researchers**; 972 project pairs and
  939 researcher pairs remain for review.
- Audit reports, the ten-sheet workbook, the source inventory and the analysis
  report were regenerated.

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

# Canada Cybersecurity Grants and Funds Analysis

[![tests](https://github.com/tassneem-ch/canada-cybersecurity-grants-analysis/actions/workflows/tests.yml/badge.svg)](https://github.com/tassneem-ch/canada-cybersecurity-grants-analysis/actions/workflows/tests.yml)
[![License: MIT](https://img.shields.io/badge/License-MIT-yellow.svg)](LICENSE)
[![Python 3.12](https://img.shields.io/badge/python-3.12-blue.svg)](https://www.python.org/)

A reproducible collection, normalisation and analysis pipeline for Canadian
cybersecurity research funding. It collects award-level records from federal
funding agencies, provincial funds, dedicated cybersecurity programs, and
federal proactive-disclosure data; classifies every project against a
24-category bilingual taxonomy; grades evidence; de-duplicates projects and
researchers; and exports a ten-sheet Excel workbook plus audit reports.

The runtime database is SQLite for portability. The SQLAlchemy models are
database-agnostic and a generated PostgreSQL DDL file is included.

**Status:** `v0.1.0` — data foundation complete. Phase 2 (reproducible analysis)
is under way: the query layer, notebooks and a generated
[analysis report](reports/ANALYSIS_REPORT.md) are in place, and federal coverage
was expanded with the full bulk CSV (`python main.py gc-bulk`). The next phases
are ML/NLP and a public dashboard. See [ROADMAP.md](ROADMAP.md),
[docs/ANALYSIS_PLAN.md](docs/ANALYSIS_PLAN.md),
[docs/ML_PLAN.md](docs/ML_PLAN.md) and
[docs/DASHBOARD_SPEC.md](docs/DASHBOARD_SPEC.md).

---

## 1. Scope

The source registry (`config/sources.json`) covers every organisation named in
the project brief, grouped as follows:

| Group | Meaning | Examples |
|---|---|---|
| A | Federal research funding agencies | NSERC, SSHRC, CIHR, CFI |
| B | Provincial and territorial funders | FRQ, Ontario Centre of Innovation, Alberta Innovates, Innovate BC, Research Manitoba, Research Nova Scotia, NBIF, Yukon/NWT/Nunavut research programs |
| C | Dedicated cybersecurity initiatives | NCC/CNC, CSIN, NRC |
| D | Universities and research centres | Canadian Institute for Cybersecurity (UNB), Cybersecurity and Privacy Institute (Waterloo), university registry |
| E | Government and public-sector research | CCCS, CSE, ISED, Public Safety, DRDC, provincial governments, federal proactive disclosure |
| F | Industry and academic partnerships | Cisco, IBM, Fortinet, TELUS, Bell, Rogers Cybersecure Catalyst, discovered partners |
| ACADEMIC | Discovery and enrichment | OpenAlex, ORCID, Crossref |

Every organisation stays in the registry even when it cannot be integrated. The
`Sources` sheet of the workbook and the standalone `SOURCE_INVENTORY.xlsx`
record its status, access method, datasets, year coverage and limitations.
Sources are never silently dropped.

### Integration status at a glance

| Status | Meaning |
|---|---|
| `integrated` | A working collector persisted award-level or project-level records. |
| `partial` | The organisation is reachable but publishes no award-level dataset, only aggregate/discovery data, or access is blocked. |
| `blocked` | Access was actively refused (for example a Cloudflare challenge). |

Currently integrated collectors: **NSERC, SSHRC, CIHR, FRQ, NCC, CSIN
attribution, GC proactive disclosure (`gc_grants`)**. CSIN is delivered through
the NCC collector because CSIN is the program under which NCC awards projects;
it has no separate project database. Discovery and enrichment sources (universities, industry, OpenAlex,
ORCID, Crossref) are marked `partial`: they can identify people, centres and
partners but do not publish award values, so they never contribute to funding
totals.

`python main.py discovery` runs those sources explicitly. It registers the
known Canadian cybersecurity research centres, inventories partner names
already discovered from official award records, enriches existing researchers
with OpenAlex/Crossref metadata where a confident match exists, and records an
availability probe (with the documented limitation) for sources that publish no
usable award data. Discovery collectors never create `Project` or `Award` rows.
ORCID's public API disallows automated access in its `robots.txt`, so ORCID is
recorded as blocked rather than scraped.

### Current build

| Metric | Value |
|---|---|
| Projects | 4,739 |
| Award records (all components) | 12,138 |
| Researchers | 6,057 |
| Researchers with ORCID (OpenAlex/Crossref) | 120 |
| Institutions | 765 |
| Research centres (discovery) | 2 |
| Partnerships | 2,239 |
| Raw source records retained | 23,046 |
| Preferred-award total | CAD 1,247,650,300 |
| Level A total | CAD 1,238,905,644 |
| Level B total (FRQ derived labels) | CAD 8,744,656 |
| Fiscal years | 1991–2027 |

Preferred-award amounts per source: NSERC 610,901,011; GC proactive disclosure
362,023,174; CIHR 120,684,959; SSHRC 95,480,766; NCC 49,815,733; FRQ 8,744,656.

The total mixes total-award commitments (NCC, GC, CIHR totals) with annual
expenditures where no total is published (NSERC, SSHRC, CIHR payments). It is a
consistent, non-double-counted sum of the best available figure per project, not
an inflation-adjusted or like-for-like comparison. The GC figure includes the
full federal bulk CSV (cyber-specific title matches only), not just the search
slices. Deduplication merged 827 projects and 40 researchers; 972 project pairs
and 939 researcher pairs remain queued for human review.

---

## 2. Quick start

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt

# Create the SQLite database and run every funding collector
python main.py full

# Or run only one source / selected years
python main.py single-source --source gc_grants
python main.py single-source --source cihr --years 2023 2024

# Maximum federal coverage: stream the full 2.4 GB proactive-disclosure CSV
# (about 1.38 million rows including amendments) and keep cyber agreements.
# Cached under data/raw/gc_grants/ and resumed in 32 MB ranges; the first run
# downloads 2.4 GB, later runs reuse the cache.
python main.py gc-bulk

# Discovery-only sources (no awards): research centres, partner inventory,
# OpenAlex/ORCID/Crossref enrichment and availability probes for blocked sources
python main.py discovery

# Post-processing
python main.py validate      # evidence grades + quality checks
python main.py dedup         # project/researcher duplicate detection
python main.py classify      # re-run the 24-category classifier
python main.py report        # Markdown audit reports
python main.py export        # ten-sheet research workbook
python main.py inventory     # standalone source inventory workbook
python main.py status        # counts and per-source coverage

# Analysis (Phase 2): regenerate reports/ANALYSIS_REPORT.md and reports/analysis/*.csv
python main.py analysis
```

The analysis layer reads the database through `analysis/queries.py` and never
writes to it. See [reports/ANALYSIS_REPORT.md](reports/ANALYSIS_REPORT.md) and
[notebooks/](notebooks).

Default output paths (from `config/settings.json`):

```
data/db/ccrf.sqlite
data/raw/<source>/...              # untouched source files and HTML copies
data/exports/Canadian_Cybersecurity_Research_Funding.xlsx
data/exports/SOURCE_INVENTORY.xlsx
reports/COLLECTION_REPORT.md
reports/DATA_QUALITY_REPORT.md
reports/SCRAPER_STATUS_REPORT.md
logs/
```

### PostgreSQL

The default runtime database is SQLite. To use PostgreSQL:

```powershell
$env:DATABASE_URL = "postgresql+psycopg://user:password@localhost:5432/ccrf"
python database/generate_schema.py     # regenerate DDL from the models
psql -d ccrf -f database/schema.sql
python main.py status
```

`database/schema.sql` is generated from `database/models.py`, so the SQLite and
PostgreSQL schemas never drift apart.

---

## 3. Repository layout

```
config/
  settings.json        HTTP politeness, paths, dedup thresholds
  sources.json         full A-F + ACADEMIC registry with status and limitations
  institutions.json    Canadian university/college lookup
  keywords_en.json     24-category English taxonomy
  keywords_fr.json     24-category French taxonomy
core/
  config.py            settings, source registry, DATABASE_URL
  utils.py             stable IDs, hashes, normalisation, amount/date parsing
  logging_setup.py
database/
  models.py            19-table normalised schema (SQLAlchemy 2.x)
  connection.py        engine/session, SQLite pragmas
  repository.py        idempotent upserts, provenance, resume state, dedup helpers
  generate_schema.py   emits database/schema.sql (PostgreSQL DDL)
scrapers/
  http.py              robots.txt, Crawl-Delay, rate limits, retries, caching, resume
  datasets.py          CKAN discovery, streaming CSV, parallel download, Wayback
  base.py              collector lifecycle, run bookkeeping
  columns.py           semantic column resolver (EN/FR aliases and typos)
  nserc_scraper.py     NSERC bulk open data (FY1991-2025)
  sshrc_scraper.py     SSHRC expenditures (FY1998-2024)
  cihr_scraper.py      CIHR annual XLSX workbooks (FY2000-01 to 2026-27)
  frq_scraper.py       FRQ annual funding lists (FY2018-19 to 2023-24)
  ncc_scraper.py       NCC funded-project pages (2023-2025)
  government_scraper.py  Federal proactive disclosure (search + 2.4 GB bulk CSV)
  discovery.py         discovery-only collectors and availability probes
                       (OpenAlex/ORCID/Crossref, centres, partners, blocked sources)
processing/
  classification.py    24-category bilingual classifier
  dedup.py             RapidFuzz project/researcher deduplication
  validation.py        evidence grading and quality checks
analysis/
  summary.py           aggregations used by the workbook and reports
  reports.py           Markdown audit reports
  queries.py           shared, tested Phase 2 analysis queries
  metrics.py           HHI, Gini, growth, index and CPI-deflation metrics
  narrative.py         generates reports/ANALYSIS_REPORT.md and CSV tables
export/
  excel_export.py      ten-sheet research workbook
  source_inventory.py  standalone source inventory workbook
docs/
  ARCHITECTURE.md      current pipeline and target platform
  ANALYSIS_PLAN.md     Phase 2 questions, methods and outputs
  ML_PLAN.md           Phase 3 classification, topics and entity resolution
  DASHBOARD_SPEC.md    Phase 4 Streamlit/Next.js dashboard specification
notebooks/
  01_coverage_and_quality.ipynb
  02_funding_trends.ipynb
scripts/
  update_all.ps1       run incremental/full pipeline and post-processing
data/exports/          published workbook and source-inventory snapshots
reports/ANALYSIS_REPORT.md    generated analysis narrative
reports/analysis/             generated CSV tables and figures
tests/                 pytest suite (parsers, classifier, dedup, export, queries)
.github/workflows/     CI test workflow
ROADMAP.md             phased plan and immediate next tasks
CONTRIBUTING.md        development and data policy
CITATION.cff           citation metadata
main.py                CLI entry point
```

Raw source files (`data/raw/`), the SQLite database (`data/db/`) and logs are
git-ignored. They are large and reproducible with the collectors.

---

## 4. Database schema

Projects are **not** stored as one flat table. The 19 tables are:

`sources`, `collection_runs`, `ingest_state`, `raw_records`,
`record_evidence`, `projects`, `project_classifications`,
`project_institution_relationships`, `researchers`,
`researcher_project_relationships`, `institutions`, `departments`,
`research_centres`, `awards`, `partnerships`, `dedup_matches`,
`review_queue`, `cybersecurity_categories`, `fx_rates`.

Key design points:

- `projects` holds the project identity and bilingual titles. Source-specific
  identifiers live in `awards.grant_identifier` and provenance in
  `raw_records` / `record_evidence`.
- One grant can have several `awards` rows (for example an annual payment, a
  total commitment, and a top-up). A stable `award_id` primary key plus a
  non-unique identity index preserves every component instead of overwriting.
- `raw_records` stores the untouched source payload (JSON) and its SHA-256 hash,
  so any derived value can be traced back to the exact source record.
- `ingest_state` records each processed asset and hash, which makes every
  collector incremental and resumable.
- `dedup_matches` and `review_queue` keep automatic merges and human-review
  candidates separate.

---

## 5. Collection methodology

### Politeness and reproducibility

- `robots.txt` is fetched and obeyed for every host.
- A `Crawl-Delay` directive is treated as a per-host **floor**, not a hint.
- Per-domain delays, bounded retries with exponential backoff, ETag /
  Last-Modified caching and HTTP Range resume are built into `scrapers/http.py`.
- No CAPTCHA, login or paywall is bypassed. Blocked sources are recorded as
  blocked with the HTTP status.
- Raw files are stored separately from processed records (`data/raw` vs the
  database and `data/processed`).
- Every run is recorded in `collection_runs` with status, counts and message.

### Per-source notes

| Source | Method | Coverage | Important limitation |
|---|---|---|---|
| NSERC | CKAN bulk CSV (awards, co-applicants, partners) | FY1991-2025 | Amounts are fiscal-year expenditures, not necessarily total award value. One FY1992 co-applicant resource returns 404 and is recorded as a failed asset. |
| SSHRC | Bulk CSV + Internet Archive fallback | FY1998-2024 | Live `/opendata` paths intermittently 404/reset; snapshots are recorded as evidence URLs. |
| CIHR | Annual XLSX workbooks, streamed with `openpyxl` read-only | FY2000-01 to 2026-27 | Both paid and total-awarded columns exist; `amount_type` keeps them separate. All 27 published workbooks (including the 2026-27 Q2 file) were downloaded, checksum-verified and processed. |
| FRQ | Public dataset pages (`data-lien`) because the CKAN API is disallowed by robots | FY2018-19 to 2023-24, three funds | No published project titles. Labels are explicitly derived from program + research object and graded Level B. |
| NCC | HTML accordion tables per competition year | 2023-2025 | Committed funds are consortium commitments; some projects list totals rather than per-partner amounts. NCC only funds cybersecurity, so all 81 listed projects are retained. |
| GC proactive disclosure | Keyword + year slices of the public search API | 2016-2026 | Deep paging and custom sorting are disallowed by robots, so the collector combines many keyword/year slices. The bulk CSV is ~2.4 GB and is not downloaded. Records include grants, contributions and other transfer payments. |
| CFI | Dashboard | — | Cloudflare HTTP 403. No bulk API found. Documented as partial; infrastructure awards are not assumed to be cybersecurity research. |
| NRC | Proactive disclosure | — | `nrc.canada.ca` returns HTTP 403 to automated clients; NRC agreements are captured through `gc_grants`. |
| CSIN | Via NCC | 2023-2025 | No standalone project database; NCC records carry the program. |

---

## 6. Classification

`processing/classification.py` implements a three-layer approach:

1. **Exact keyword matching** against a 24-category bilingual taxonomy
   (`config/keywords_en.json`, `config/keywords_fr.json`). Terms are
   accent-folded and matched on word boundaries; French and English terms are
   both applied to every record.
2. **Optional semantic layer** (sentence embeddings) when the optional model is
   installed. It is off by default and never replaces exact evidence.
3. **Human review**: low-confidence or ambiguous records are queued in
   `review_queue` with the matched terms and score.

The 24 categories are: `network_security`, `ai_cybersecurity`, `ml_security`,
`cryptography`, `post_quantum`, `privacy_data_protection`, `cloud_security`,
`distributed_systems_security`, `software_app_security`, `malware`,
`intrusion_detection`, `digital_forensics`, `cybercrime`, `iot_security`,
`ics_security`, `critical_infrastructure`, `blockchain_security`,
`identity_access`, `authentication`, `human_centric`,
`awareness_social_engineering`, `secure_communications`, `governance_policy`,
`emerging`.

Bare generic terms (`exploit`, `forensic analysis`) are deliberately not strong
signals; `digital forensic analysis` / `analyse judiciaire numérique` are. A
project must clear a minimum weighted score, and ambiguity between the top two
categories is flagged for review.

Dedicated cybersecurity programs (NCC) are marked `source_program` when the
published wording alone would not clear the threshold; this is recorded in the
classification method, not hidden.

---

## 7. Evidence levels

| Level | Definition | Used in definitive rankings? |
|---|---|---|
| A | Official first-party record (funder open data or official project list) with an identifiable project/grant and a stated or explicitly undisclosed amount. | Yes |
| B | First-party data with a derived or incomplete field (for example FRQ labels, since FRQ publishes no titles; or a GC record without an agreement title). | No |
| C | Third-party discovery/enrichment data (OpenAlex, ORCID, Crossref) not matched to an official award. | No |

Unverified records are exported in the `Unverified_Records` sheet and are never
mixed into Level A totals. An undisclosed amount is stored as blank/unknown, not
zero.

---

## 8. De-duplication

`processing/dedup.py` combines title similarity (RapidFuzz token-sort and
partial ratio), grant identifiers, researcher names, ORCID, institution overlap
and award year.

- score **≥ 95** → automatic merge
- **80-94** → queued for human review; records are left untouched
- **< 80** → no merge, no queue entry

Blocking is by grant identifier, title tokens and surname, so the full database
(~5k projects, ~5k researchers) is processed in seconds. Merges preserve awards,
partnerships, institution links, researcher roles, the strongest classification
and all evidence, and record the merge in `dedup_matches` and the survivor's
notes.

---

## 9. Amount handling

Funders publish different kinds of amounts, and summing them naively
double-counts:

- `payment` / `paid_fiscal_year` / `expenditure` — annual expenditure
- `total` / `total_awarded` / `committed` — total award or commitment
- `research_amount` — FRQ research portion
- `agreement_value` — federal proactive-disclosure agreement value

`analysis.summary.preferred_awards()` selects **one** consistent set for
totals: totals/commitments win when present, otherwise annual payments. The two
are never added together. `Awards` keeps every component with its
`Amount_Type`; a source-specific `Component_Key` (for example the NSERC
installment) distinguishes several components of the same grant and year.

---

## 10. Outputs

### Research workbook (10 sheets)

`data/exports/Canadian_Cybersecurity_Research_Funding.xlsx`

1. **Projects** — one row per project with titles, institution, PI, category,
   amount, fiscal years, grant IDs, verification level and notes.
2. **Researchers** — linked projects, PI roles, ORCID, institution.
3. **Awards** — every award component with original amount, currency, CAD
   amount, amount type, award/fiscal year and grant identifier.
4. **Institutions** — funding attributed to each institution (split evenly when
   several institutions share a project).
5. **Partnerships** — collaborators and partners, with disclosed/undisclosed
   contribution status.
6. **Funding_Summary** — by fiscal year, agency × fiscal year, and category ×
   agency.
7. **Sources** — every registry entry with status, access method, datasets,
   year coverage and limitations.
8. **Data_Dictionary** — field definitions and amount-type semantics.
9. **Collection_Coverage** — persisted rows and the latest run status per
   source.
10. **Unverified_Records** — Level B/C records excluded from definitive
    rankings, with the reason.

### Audit artefacts

- `data/exports/SOURCE_INVENTORY.xlsx` — Groups, Source_Inventory, Datasets,
  Coverage_Limitations and Read_Me sheets.
- `reports/COLLECTION_REPORT.md` — per-organisation coverage and amounts.
- `reports/DATA_QUALITY_REPORT.md` — totals, verification levels, category
  counts, review queue, dedup decisions and known limitations.
- `reports/SCRAPER_STATUS_REPORT.md` - whether the collector is implemented, last
  run status, records kept and the reason/limitation for every source, including
  sources that were never run.

---

## 11. Tests

```powershell
python -m pytest -q tests
```

The suite covers amount/date parsing and accent folding, English/French
classification, generic-machine-learning rejection, dedup auto-merge and
non-merge cases, researcher merging, FRQ/SSHRC column resolution, the
ten-sheet workbook contract, analysis metrics and query totals, and report
generation.

---

## 12. Known limitations

- **FRQ** publishes no project titles; labels are derived and Level B. Earlier
  years (before 2018-19) exist only as HTML/PDF competition results and are not
  yet parsed.
- **CFI** is behind Cloudflare (HTTP 403) and has no public bulk API. No CFI
  awards are included.
- **NRC** blocks automated access to its own site (HTTP 403); its agreements are
  captured only through federal proactive disclosure.
- **Universities, industry and academic APIs** are discovery sources. They do
  not publish award values, so they are not used for funding totals.
- **OpenAlex** enrichment may hit a shared free budget (HTTP 401); set
  `OPENALEX_API_KEY` to use a personal key. A keyed run enriched 119 existing
  researchers and raised ORCID coverage to 120. **ORCID** remains blocked by
  its own `robots.txt`.
- **Federal grants** are fully covered only in `gc-bulk` mode, which streams
  the published 2.4 GB CSV. The default search mode reads the first result page
  per keyword/year because `search.open.canada.ca/robots.txt` disallows
  `page=` deep paging and `sort=`. Bulk mode caches the CSV locally, collapses
  amendments to the latest amendment number, and requires a curated
  cyber-specific anchor (generic `security`, `privacy`, `identity` or `data`
  terms are not enough). A core cyber term in the **title** is required; numeric
  titles are recovered only for a very confident core-technical match.
- **CIHR** publishes one workbook per fiscal year. All 27 published workbooks
  (2000-01 through 2026-27 Q2) were downloaded and processed. Downloads are
  resumable and validated against `Content-Length` plus a completion marker, so
  interrupted transfers are retried rather than treated as cached.
- **Amounts are not adjusted for inflation** and foreign-currency awards without
  a published CAD conversion are left blank rather than estimated.
- The SQLite database is the runtime default; PostgreSQL users should apply
  `database/schema.sql` and set `DATABASE_URL`.

---

## 13. Ethics and provenance

This project uses only public, first-party or openly licensed sources. It
respects `robots.txt` and crawl delays, identifies itself with a descriptive
User-Agent, does not bypass authentication, CAPTCHAs or paywalls, and keeps raw
source copies so that every processed value can be audited. No missing amount,
title or identifier is invented; missing values remain blank and are flagged.

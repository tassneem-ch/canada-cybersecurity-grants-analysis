# Roadmap

**Project:** Canada Cybersecurity Grants and Funds Analysis
**Current release:** `v0.1.0` — data foundation
**Last updated:** 2026-11-26

This roadmap turns the completed collection pipeline into an open analysis
platform. Phase 1 is finished; the next work is analysis, then machine learning,
then a public dashboard and API.

| Phase | Focus | Status |
|---|---|---|
| 0 | Project setup, licensing, CI, documentation | ✅ complete |
| 1 | Data collection, normalisation, classification, deduplication, workbook | ✅ complete |
| 2 | Reproducible analysis and published findings | 🚧 in progress |
| 3 | ML/NLP for classification, topic discovery and entity resolution | planned |
| 4 | Public dashboard (Streamlit MVP → Next.js/FastAPI) | planned |
| 5 | Read-only API, scheduled ingestion, PostgreSQL deployment | planned |
| 6 | Community release, DOI, data updates, governance | ongoing |

---

## Phase 1 — Data foundation (complete)

Delivered in `v0.1.0`:

- 38-source registry across groups A–F and ACADEMIC, with status and limitations.
- Award-level collectors for NSERC, SSHRC, CIHR, FRQ, NCC, CSIN attribution and
  Government of Canada proactive disclosure (`gc_grants`), including a bulk
  mode (`python main.py gc-bulk`) that streams the full 2.4 GB federal CSV and
  collapses amendments to the latest value.
- Discovery-only collectors for research centres, partner inventory,
  OpenAlex/Crossref enrichment and availability probes for blocked sources.
- 24-category bilingual taxonomy with exact-keyword classification and an
  optional semantic layer.
- RapidFuzz deduplication with auto-merge/review thresholds and a review queue.
- Evidence levels A/B/C; only Level A is used in definitive rankings.
- SQLite runtime database, portable SQLAlchemy models and PostgreSQL DDL.
- Ten-sheet Excel workbook, source inventory and audit reports.
- 27 automated tests and a documented, reproducible CLI.

**Current snapshot:** 4,739 projects · 12,138 award records · CAD 1.25B
preferred-award total · fiscal years 1991–2027.

---

## Phase 2 — Analysis (next, ~4 weeks)

Goal: turn the database into a set of reproducible, citable findings.

### 2.1 Analysis notebooks

Create `notebooks/` with numbered, re-runnable notebooks that read only from
`data/db/ccrf.sqlite` (or `DATABASE_URL`):

| Notebook | Question |
|---|---|
| `01_coverage_and_quality.ipynb` | What is covered, what is missing, and how reliable is each source? |
| `02_funding_trends.ipynb` | How has funding changed by year, funder and category? |
| `03_institutions_and_pis.ipynb` | Which institutions and researchers attract funding, and how concentrated is it? |
| `04_categories_and_emerging_topics.ipynb` | Which cybersecurity areas grow or decline? |
| `05_collaboration_and_cofunding.ipynb` | Who collaborates, and where do funders co-invest? |
| `06_regional_distribution.ipynb` | How is funding distributed by province and institution type? |
| `07_data_quality_and_bias.ipynb` | How do disclosure gaps, language and classification choices affect conclusions? |

Each notebook must:

1. state the question and the caveats;
2. use a small shared query layer (`analysis/queries.py`) rather than ad-hoc SQL;
3. export headline tables to `reports/analysis/*.csv` and figures to
   `reports/analysis/figures/*.png` or `.svg`;
4. finish with a short markdown interpretation.

### 2.2 Analysis modules

Add to `analysis/`:

- `queries.py` — reusable, tested queries for trends, concentration and networks.
- `metrics.py` — HHI, Gini, year-over-year growth, real vs nominal amounts,
  coverage ratios.
- `networks.py` — institution/researcher collaboration graphs.
- `narrative.py` — generate `reports/ANALYSIS_REPORT.md` from computed tables.

### 2.3 Headline questions

1. How has Canadian cybersecurity research funding evolved from 1991 to 2027?
2. Which funders dominate, and how much is cross-funder co-investment?
3. Which institutions and PIs are most funded, and how concentrated is the field?
4. Which cybersecurity categories are growing (AI security, post-quantum, IoT)?
5. How much funding is disclosed versus undisclosed, and how does that bias totals?
6. How does funding map onto provinces, population and GDP?
7. What changed after major federal cyber strategies (2019, 2022, 2025)?
8. How bilingual and complete are the underlying records?

### 2.4 Definition of done

- [x] `analysis/queries.py` and `analysis/metrics.py` implemented and tested.
- [x] `python main.py analysis` regenerates every number in the report.
- [x] A “what the data can and cannot say” section is published.
- [x] Two of seven notebooks run end-to-end from a clean checkout plus the database.
- [ ] Remaining five notebooks (`03`–`07`) completed.
- [ ] Figures committed for every notebook.

---

## Phase 3 — ML and NLP (after analysis, ~6–8 weeks)

Goal: improve classification and entity resolution, and discover topics without
fabricating funding values.

### 3.1 Labelled evaluation set

- Sample 300–500 projects stratified by source and category.
- Two annotators label relevance and main/secondary categories.
- Store labels in `data/labels/` (small, versioned CSV/JSON) with an annotation
  guide and inter-annotator agreement.
- Never overwrite source data; labels are separate evidence.

### 3.2 Classification

- Baseline: current exact-keyword classifier.
- Model A: TF-IDF + logistic regression / linear SVM.
- Model B: sentence embeddings (`all-MiniLM-L6-v2` or a bilingual model) +
  logistic regression or a small transformer head.
- Model C: fine-tuned bilingual transformer (e.g. XLM-R) if data volume supports it.
- Compare with precision, recall, F1, calibration and per-category errors.
- Use active learning: route low-confidence records to `review_queue`.

### 3.3 Topic discovery

- BERTopic or NMF on titles/abstracts, per funder and per period.
- Validate topics against the 24-category taxonomy.
- Publish topic trends with representative projects, not synthetic labels.

### 3.4 Entity resolution

- Improve project/researcher matching with embeddings plus rules.
- Evaluate precision/recall on a labelled pair set.
- Keep the existing thresholds: auto-merge ≥95, review 80–94, no merge <80.

### 3.5 Amounts and disclosure

- **Do not impute undisclosed amounts into totals.**
- Optional: model the probability that an award discloses an amount, and report
  amount ranges with explicit uncertainty, clearly separated from observed totals.

### 3.6 Definition of done

- Reproducible training scripts in `models/` with pinned dependencies.
- Model card (`docs/MODEL_CARD.md`) covering data, metrics, limitations and bias.
- A held-out evaluation report and a comparison against the keyword baseline.

---

## Phase 4 — Dashboard (after Phase 2, can overlap Phase 3)

Goal: a public, bilingual, accessible view of the data.

### 4.1 MVP — Streamlit (2–3 weeks)

- Pages: Overview, Funding Trends, Institutions, Categories, Project Explorer,
  Data Quality, Methodology.
- Plotly charts, province map, searchable project table, CSV download.
- Reads a read-only SQLite snapshot or a small Postgres instance.
- Deploy on Streamlit Community Cloud.

### 4.2 Production — Next.js + FastAPI (4–6 weeks)

- `apps/web` (Next.js/React, TypeScript) and `apps/api` (FastAPI).
- PostgreSQL (Supabase/Neon) loaded from the pipeline.
- Server-side caching, pagination and rate limits.
- EN/FR locale switching, WCAG 2.1 AA, mobile-first layout.
- Shareable URLs for funder/institution/category views.

### 4.3 Dashboard definition of done

- Public URL, no login, reproducible data refresh.
- Lighthouse performance/accessibility scores documented.
- Every chart links to its methodology and source limitations.

---

## Phase 5 — API and scheduled ingestion

- FastAPI endpoints: `/projects`, `/awards`, `/researchers`, `/institutions`,
  `/summary`, `/coverage`.
- OpenAPI schema and example queries.
- GitHub Actions scheduled job to re-run `incremental`, `classify`, `validate`,
  `dedup`, `report`, `export` and publish a new snapshot.
- PostgreSQL migration path and backups.
- Health checks, structured logs and basic metrics.

---

## Phase 6 — Community and sustainability

- `v0.1.0` GitHub release with the workbook and source inventory as assets.
- Zenodo DOI for each data snapshot.
- Issue templates, contribution guide, code of conduct.
- Data dictionary and methodology versioning.
- Annual refresh note and a changelog for source changes.

---

## Immediate next 10 tasks

- [x] Create `analysis/queries.py` and `analysis/metrics.py`.
- [x] Add `notebooks/01_coverage_and_quality.ipynb`.
- [x] Add `notebooks/02_funding_trends.ipynb`.
- [x] Publish `reports/ANALYSIS_REPORT.md` with caveats.
- [x] Tag `v0.1.0` and attach the workbook to a GitHub release.
- [ ] Add `notebooks/03_institutions_and_pis.ipynb`.
- [ ] Add `notebooks/04_categories_and_emerging_topics.ipynb`.
- [ ] Add `notebooks/05_collaboration_and_cofunding.ipynb`.
- [ ] Build the Streamlit MVP.
- [ ] Label the first 200 projects for ML evaluation.

---

## Risks and mitigations

| Risk | Mitigation |
|---|---|
| Funders change URLs or file formats | Asset checks, completion markers, per-source tests, documented retries |
| Blocked sources (CFI, NRC, some industry) | Recorded as `partial`/`blocked`; never bypass CAPTCHA or robots |
| Undisclosed amounts | Blank, never zero; totals label disclosure gaps |
| Name ambiguity in deduplication | Conservative thresholds, review queue, labelled pair evaluation |
| Classification bias | Bilingual taxonomy, human review, per-category evaluation |
| Privacy / sensitive research | Only public award metadata; no personal contact data beyond public profiles |
| Reproducibility drift | Pinned dependencies, snapshots, CI, release assets |
| Scope creep in dashboard | Ship Streamlit MVP before the production frontend |

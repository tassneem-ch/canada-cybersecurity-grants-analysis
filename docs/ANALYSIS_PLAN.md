# Analysis Plan

This plan defines the first analytical release after the data foundation. It is
deliberately conservative: the data is award metadata, not a complete census of
Canadian cybersecurity research spending.

## 1. Analytical principles

1. **Reproducibility** — every figure comes from a query in `analysis/queries.py`
   or a numbered notebook, not a manual spreadsheet edit.
2. **Disclosure honesty** — an undisclosed amount is missing, never zero. Totals
   state which sources and amount types are included.
3. **No double counting** — `preferred_awards()` chooses totals over annual
   payments; the two are never added together.
4. **Separate evidence levels** — Level A (official first-party award records)
   drives definitive rankings; Level B (FRQ derived labels) and Level C
   (discovery) are shown separately.
5. **Bilingual awareness** — English and French titles are preserved; keyword
   classification uses both dictionaries.

## 2. Core questions and methods

### Q1. Coverage and data quality

- Records, projects, awards and distinct funders by source and fiscal year.
- Missing amounts, missing institutions, missing titles, missing researcher links.
- Cross-source overlap before/after deduplication.
- Method: SQL aggregates, coverage matrix, missingness heatmap.

### Q2. Funding trends

- Nominal totals by fiscal year, funder and amount type.
- Index to 2000 = 100; optional CPI deflation using Statistics Canada CPI.
- Year-over-year growth and structural breaks around federal cyber strategies.
- Method: `preferred_awards()`, time series, small multiples.

### Q3. Institutions and principal investigators

- Funding by institution, province and institution type.
- Top PIs by preferred-award total and project count.
- Concentration: Herfindahl–Hirschman Index (HHI), Gini, top-10 share.
- Method: institution links, PI roles, concentration metrics.

### Q4. Categories and emerging topics

- Project counts and funding by 24-category taxonomy.
- Growth rates for AI security, post-quantum, IoT, critical infrastructure,
  privacy and governance.
- Keyword/embedding topic trends as a cross-check.
- Method: `project_classifications`, per-category trends, topic model later.

### Q5. Collaboration and co-funding

- Institution co-occurrence network; researcher co-PI network.
- Projects with multiple funders or multiple institutions.
- Method: `project_institution_relationships`, `researcher_project_relationships`,
  `partnerships`; NetworkX metrics (degree, components, modularity).

### Q6. Regional distribution

- Funding per province, per institution, per capita and as a share of provincial
  GDP (optional contextual joins).
- Method: province aggregation, normalized shares, choropleth map.

### Q7. Disclosure and bias

- Share of awards with disclosed amounts, by funder and year.
- How rankings change if undisclosed awards are excluded vs counted as projects.
- Language coverage and classification confidence.
- Method: missingness analysis, sensitivity tables.

## 3. Outputs

```
analysis/queries.py                 shared, tested queries
analysis/metrics.py                 HHI, Gini, growth, deflation helpers
analysis/networks.py                collaboration graph builders
notebooks/01_...ipynb               executable analyses
reports/analysis/*.csv              headline tables
reports/analysis/figures/*.svg      publication-ready figures
reports/ANALYSIS_REPORT.md          narrative with caveats
```

## 4. Figure standards

- SVG for web, 300 dpi PNG for slides.
- Colour-blind-safe palette; no red/green-only encoding.
- Every figure title states the unit, period and amount type.
- Captions include the source list and the number of excluded/undisclosed records.

## 5. Interpretation rules

- Say “observed award value”, not “total research spending”.
- Say “preferred-award total” and list the amount types.
- Do not rank institutions on a single year without showing coverage.
- Do not compare NSERC annual expenditures directly with NCC commitments without
  a caveat.
- Flag FRQ labels as derived and Level B.
- Report confidence intervals or sensitivity ranges where aggregation is unstable.

## 6. First release checklist

- [x] `analysis/queries.py` covered by tests (`tests/test_queries.py`).
- [x] `reports/ANALYSIS_REPORT.md` reviewed for caveats.
- [x] README links to the analysis report.
- [x] CSV tables committed under `reports/analysis/`.
- [ ] All seven notebooks execute from a clean checkout.
- [ ] Figures committed for every notebook.

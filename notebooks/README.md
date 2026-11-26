# Notebooks

Numbered, reproducible analyses. Each notebook must run from the repository root
against `data/db/ccrf.sqlite` (or `DATABASE_URL`) and export its tables and
figures under `reports/analysis/`.

## Planned

| Notebook | Purpose |
|---|---|
| `01_coverage_and_quality.ipynb` | Coverage matrix, missingness, source limitations |
| `02_funding_trends.ipynb` | Funding by year, funder and amount type |
| `03_institutions_and_pis.ipynb` | Institutional/PI concentration and rankings |
| `04_categories_and_emerging_topics.ipynb` | Category trends and emerging areas |
| `05_collaboration_and_cofunding.ipynb` | Co-investment and collaboration networks |
| `06_regional_distribution.ipynb` | Provincial and institutional geography |
| `07_data_quality_and_bias.ipynb` | Disclosure, language and sensitivity analysis |

## Conventions

- Read-only: never modify the database from a notebook.
- Use `analysis/queries.py` for shared queries.
- State the question, filters and caveats at the top.
- Export headline tables to CSV and figures to SVG/PNG.
- End with a short interpretation and limitations.
- Keep outputs small; do not commit large intermediate files.

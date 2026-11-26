# Canadian Cybersecurity Research Funding — Analysis Report

Generated: 2026-11-26 21:27 UTC

Database snapshot: **4,585 projects**, **11,970 award records**,
**6,057 researchers**, **640 institutions**,
**38 registered sources**. Fiscal years
1991–2027.

This report is generated from `data/db/ccrf.sqlite` by `python main.py analysis`.
Every figure below is reproducible from the query layer in `analysis/queries.py`.
Amounts are **observed award values**, not a census of all Canadian cybersecurity
research spending.

> **Amount rule.** Preferred-award totals use one consistent row per project:
> a published total wins over annual payments, so the two are never added.
> Undisclosed amounts are excluded, never counted as zero.

## 1. Headline metrics

| Metric | Value |
|---|---|
| Projects | 4,585 |
| Award records | 11,970 |
| Preferred award rows used in totals | 11,376 |
| Researchers | 6,057 |
| Institutions | 640 |
| Partnerships | 2,239 |
| Research centres (discovery) | 2 |
| Preferred-award total | CAD 1,082,217,408.38 |
| Level A total (official first-party records) | CAD 1,073,472,752.38 |
| Level B total (derived FRQ labels) | CAD 8,744,656.00 |

Level A records alone drive definitive rankings. Level B records are shown
separately and are **not** mixed into the Level A total.

## 2. What the data covers

| Source group | Sources | Projects | Award_Records | Amount (CAD) | Share (%) |
|---|---|---|---|---|---|
| A | 3 | 4,163 | 11,433 | 827,066,736.02 | 76.42 |
| E | 1 | 263 | 292 | 196,590,282.95 | 18.17 |
| C | 1 | 81 | 81 | 49,815,733.41 | 4.60 |
| B | 1 | 78 | 164 | 8,744,656.00 | 0.81 |

Only sources with at least one collected project are shown. The full 38-source
registry, including blocked and discovery-only sources, is in
`reports/SCRAPER_STATUS_REPORT.md` and `data/exports/SOURCE_INVENTORY.xlsx`.

Sources with collected awards (all evidence levels, including Level B FRQ):

| Source_ID | Funder | Projects | Award_Records | Amount (CAD) | Share (%) |
|---|---|---|---|---|---|
| nserc | Natural Sciences and Engineering Research Council of Canada | 3,080 | 9,001 | 610,901,011.11 | 56.45 |
| gc_grants | Government of Canada proactive disclosure - grants and contributions | 276 | 292 | 196,590,282.95 | 18.17 |
| cihr | Canadian Institutes of Health Research | 304 | 313 | 120,684,959.11 | 11.15 |
| sshrc | Social Sciences and Humanities Research Council of Canada | 769 | 1,553 | 95,480,765.80 | 8.82 |
| ncc | National Cybersecurity Consortium | 81 | 81 | 49,815,733.41 | 4.60 |
| frq | Fonds de recherche du Québec | 78 | 136 | 8,744,656.00 | 0.81 |

## 3. Funding over time

Fiscal years 2026 and 2027 contain only partial or forward-committed records and are **not** comparable with complete years.

| Fiscal_Year | Amount (CAD) | Award_Records | Projects | Share (%) |
|---|---|---|---|---|
| 2018 | 46,316,916.00 | 597 | 583 | 4.31 |
| 2019 | 91,854,592.00 | 661 | 633 | 8.56 |
| 2020 | 109,984,294.71 | 710 | 687 | 10.25 |
| 2021 | 66,366,709.98 | 700 | 681 | 6.18 |
| 2022 | 79,224,161.77 | 838 | 811 | 7.38 |
| 2023 | 139,155,838.31 | 927 | 909 | 12.96 |
| 2024 | 149,555,530.90 | 1,015 | 957 | 13.93 |
| 2025 | 122,004,232.22 | 928 | 875 | 11.37 |
| 2026 | 24,077,571.21 | 40 | 40 | 2.24 |
| 2027 | 8,237,673.54 | 25 | 25 | 0.77 |

Indexed series (2000 = 100) and year-over-year growth:

| Fiscal_Year | Amount (CAD) | YoY (%) | Index (2000=100) |
|---|---|---|---|
| 2016 | 22,656,692.96 | 15.84 | 1,064.62 |
| 2017 | 35,667,304.00 | 57.43 | 1,675.98 |
| 2018 | 46,316,916.00 | 29.86 | 2,176.40 |
| 2019 | 91,854,592.00 | 98.32 | 4,316.18 |
| 2020 | 109,984,294.71 | 19.74 | 5,168.08 |
| 2021 | 66,366,709.98 | -39.66 | 3,118.52 |
| 2022 | 79,224,161.77 | 19.37 | 3,722.69 |
| 2023 | 139,155,838.31 | 75.65 | 6,538.83 |
| 2024 | 149,555,530.90 | 7.47 | 7,027.51 |
| 2025 | 122,004,232.22 | -18.42 | 5,732.89 |
| 2026 | 24,077,571.21 | -80.26 | 1,131.39 |
| 2027 | 8,237,673.54 | -65.79 | 387.08 |

The series mixes annual expenditures (NSERC, SSHRC, CIHR payments) with total
commitments (NCC, GC agreements, CIHR totals). It is a consistent sum of the
best available figure per project, not an inflation-adjusted or like-for-like
comparison.

## 4. Funders and amount types

| Source_ID | Funder | Projects | Award_Records | Amount (CAD) | Share (%) |
|---|---|---|---|---|---|
| nserc | Natural Sciences and Engineering Research Council of Canada | 3,080 | 9,001 | 610,901,011.11 | 56.91 |
| gc_grants | Government of Canada proactive disclosure - grants and contributions | 276 | 292 | 196,590,282.95 | 18.31 |
| cihr | Canadian Institutes of Health Research | 304 | 313 | 120,684,959.11 | 11.24 |
| sshrc | Social Sciences and Humanities Research Council of Canada | 769 | 1,553 | 95,480,765.80 | 8.89 |
| ncc | National Cybersecurity Consortium | 81 | 81 | 49,815,733.41 | 4.64 |

FRQ (Level B, derived labels) is excluded from this Level A table and appears
only in the all-level coverage table above.

| Amount_Type | Amount (CAD) | Award_Records | Projects | Share (%) |
|---|---|---|---|---|
| expenditure | 610,901,011.11 | 9,001 | 3,080 | 56.91 |
| agreement_value | 196,590,282.95 | 292 | 276 | 18.31 |
| total_awarded | 120,684,959.11 | 313 | 304 | 11.24 |
| payment | 95,480,765.80 | 1,553 | 769 | 8.89 |
| committed | 49,815,733.41 | 81 | 81 | 4.64 |

Annual expenditures and total commitments cannot be added as if they were the
same measure. The amount-type table makes the composition explicit.

## 5. Categories

| Category | Key | Projects | Award_Records | Amount (CAD) | Share (%) |
|---|---|---|---|---|---|
| Other Emerging Cybersecurity Topics | emerging | 590 | 1,204 | 342,954,114.26 | 31.95 |
| Privacy and Data Protection | privacy_data_protection | 1,219 | 3,021 | 230,959,696.20 | 21.52 |
| Secure Communications | secure_communications | 272 | 706 | 123,323,662.33 | 11.49 |
| Cryptography | cryptography | 686 | 2,264 | 110,378,488.92 | 10.28 |
| Security Awareness and Social Engineering | awareness_social_engineering | 293 | 527 | 60,212,526.47 | 5.61 |
| Network Security | network_security | 200 | 610 | 29,132,640.26 | 2.71 |
| Malware Detection | malware | 170 | 317 | 26,699,641.94 | 2.49 |
| Critical Infrastructure Security | critical_infrastructure | 101 | 254 | 19,870,009.95 | 1.85 |
| Identity and Access Management | identity_access | 139 | 364 | 19,380,954.71 | 1.81 |
| Authentication | authentication | 148 | 365 | 17,387,167.00 | 1.62 |
| Internet of Things Security | iot_security | 98 | 297 | 16,473,523.40 | 1.53 |
| Software and Application Security | software_app_security | 103 | 289 | 15,078,787.33 | 1.40 |

`emerging` is a residual bucket for projects that match cybersecurity language
but not a specific sub-category; it should not be read as a technology area.

Category totals over time are exported to `reports/analysis/category_trends.csv`.

## 6. Institutions and concentration

| Institution | Province | Type | Projects | Award_Records | Amount (CAD) | Share (%) |
|---|---|---|---|---|---|---|
| University of Waterloo | Ontario | university | 446 | 1,348 | 140,797,296.71 | 13.26 |
| University of Toronto | Ontario | university | 410 | 938 | 88,795,861.43 | 8.36 |
| Concordia University | Quebec | university | 133 | 377 | 75,706,183.00 | 7.13 |
| University of Ottawa | Ontario | university | 241 | 643 | 50,280,694.50 | 4.73 |
| Mastercard Technologies Canada ULC | Unknown | company | 1 | 1 | 49,000,000.00 | 4.61 |
| PUC DISTRIBUTION INC. | Unknown | company | 5 | 5 | 48,073,660.00 | 4.53 |
| University of British Columbia | British Columbia | university | 279 | 622 | 47,243,715.39 | 4.45 |
| Dalhousie University | Nova Scotia | university | 103 | 267 | 36,554,299.50 | 3.44 |
| Université de Montréal | Quebec | university | 98 | 287 | 36,481,476.83 | 3.44 |
| University of Calgary | Alberta | university | 185 | 579 | 33,102,780.15 | 3.12 |
| McGill University | Quebec | university | 147 | 358 | 28,446,839.82 | 2.68 |
| Polytechnique Montréal | Quebec | university | 95 | 281 | 24,925,855.50 | 2.35 |
| Carleton University | Ontario | university | 171 | 535 | 24,603,823.33 | 2.32 |
| Queen's University | Ontario | university | 123 | 323 | 22,600,856.67 | 2.13 |
| Simon Fraser University | British Columbia | university | 121 | 327 | 19,761,168.99 | 1.86 |

Institution concentration across 391 funded institutions:

| Metric | Value |
|---|---|
| Total attributed | CAD 1,061,906,432.36 |
| HHI (0–1) | 0.0463 |
| Gini (0 = equal) | 0.9032 |
| Top-10 share | 57.07% |

Multi-institution projects split their amount equally across linked
institutions, so institution totals are additive with the overall total.

## 7. Geography

| Province | Amount (CAD) | Award_Records | Projects | Share (%) |
|---|---|---|---|---|
| Ontario | 439,316,895.72 | 5,724 | 2,109 | 41.37 |
| Quebec | 222,786,831.49 | 2,183 | 823 | 20.98 |
| Unknown | 178,933,530.76 | 277 | 232 | 16.85 |
| British Columbia | 86,404,075.38 | 1,317 | 544 | 8.14 |
| Alberta | 57,786,410.82 | 917 | 327 | 5.44 |
| Nova Scotia | 39,070,545.50 | 342 | 132 | 3.68 |
| New Brunswick | 11,564,914.17 | 195 | 76 | 1.09 |
| Manitoba | 8,834,695.12 | 264 | 81 | 0.83 |
| Saskatchewan | 8,082,052.11 | 203 | 78 | 0.76 |
| Newfoundland and Labrador | 4,822,447.01 | 132 | 44 | 0.45 |
| Outside Canada | 2,747,388.28 | 117 | 49 | 0.26 |
| Other / unrecognised | 1,206,135.00 | 47 | 22 | 0.11 |
| Prince Edward Island | 350,511.00 | 18 | 5 | 0.03 |

Province labels are canonicalised (`ON` → Ontario, `Qu?bec` → Quebec).
Institutions outside Canada are grouped as **Outside Canada**; values that
cannot be mapped to a province are grouped as **Other / unrecognised** rather
than guessed. `Unknown` is a large bucket because some funders do not publish
an institution province.

Province concentration across displayed groups:

| Metric | Value |
|---|---|
| HHI (0–1) | 0.2548 |
| Gini (0 = equal) | 0.6984 |
| Top-3 share | 79.20% |

## 8. Researchers

| Name | Institution | Projects | Amount (CAD) | Share (%) |
|---|---|---|---|---|
| Dean, Charmaine | University of Waterloo | 2 | 30,016,556.50 | 18.71 |
| Barker, Andrew | University of Waterloo | 1 | 18,033,146.50 | 11.24 |
| Evans, Tim | Concordia University | 1 | 13,071,606.88 | 8.15 |
| Bérubé, Dominique | Concordia University | 1 | 13,071,606.88 | 8.15 |
| Diamantoudi, Effrosyni | Concordia University | 1 | 13,071,606.88 | 8.15 |
| Concordia University | Concordia University | 1 | 13,071,606.88 | 8.15 |
| Forrest, Tracey | University of Waterloo | 1 | 9,207,594.00 | 5.74 |
| Université de Montréal | Université de Montréal | 4 | 6,053,612.00 | 3.77 |
| Lyon, David | Queen's University | 10 | 4,887,197.00 | 3.05 |
| Morandotti, Roberto | Institut national de la recherche scientifique | 16 | 4,810,537.50 | 3.00 |
| Kerr, Ian | University of Ottawa | 2 | 3,953,341.00 | 2.46 |
| Fung, Benjamin | McGill University | 10 | 3,674,519.00 | 2.29 |

PI attribution splits a project's amount equally across its principal
investigators. Researcher names come from award records and have not all been
disambiguated; the review queue still contains unresolved pairs. A few rows are
institution names rather than people (for example `Concordia University`), so
treat this table as a starting point for review, not a definitive ranking.

## 9. Collaboration and co-funding

Projects with more than one funder: **3**.

| Title | Funders | Funder count | Amount (CAD) |
|---|---|---|---|
| ELECTRIFYING SOCIETY: TOWARDS DECARBONIZED RESILIENT COMMUNITIES | nserc; sshrc | 2 | 52,286,427.50 |
| KM - SERENE - Smart Cybersecurity Network / Réseau Intégré sur la Cybersécurité | nserc; sshrc | 2 | 2,200,000.00 |
| Prédire l'évolution de l'hépatite C par la fédrération de données et l'intelligence artificielle enjeux éthiques, juridistique, sociaux et de vie privée | nserc; sshrc | 2 | 321,680.00 |

Top institution collaboration pairs:

| Institution_A | Institution_B | Projects | Amount (CAD) |
|---|---|---|---|
| Toronto Metropolitan University | University of Toronto | 16 | 5,735,667.03 |
| University of Regina | University of Calgary | 2 | 217,540.00 |
| Toronto Metropolitan University | McMaster University | 2 | 245,250.00 |
| Concordia University | McGill University | 2 | 240,347.50 |
| McGill University | Université de Montréal | 2 | 71,271.50 |
| Dalhousie University | University of Ottawa | 2 | 269,257.50 |
| Université de Sherbrooke | Polytechnique Montréal | 2 | 260,874.00 |
| Toronto Metropolitan University | University of Ottawa | 2 | 110,560.00 |
| Dalhousie University | York University | 1 | 82,500.00 |
| Saint Mary's University | University of Manitoba | 1 | 38,250.00 |

## 10. Data quality

| Field | Total | Missing | Missing (%) |
|---|---|---|---|
| Project title missing | 4,585 | 0 | 0.00 |
| Project start date missing | 4,585 | 3,940 | 85.93 |
| Project has no institution link | 4,585 | 32 | 0.70 |
| Project has no researcher link | 4,585 | 344 | 7.50 |
| Award amount missing | 11,970 | 0 | 0.00 |
| Award fiscal year missing | 11,970 | 0 | 0.00 |
| Award grant identifier missing | 11,970 | 866 | 7.23 |
| Researcher ORCID missing | 6,057 | 5,937 | 98.02 |

Key gaps:

- Award amounts are fully disclosed in the collected records.
- Project start dates are missing for most records; use fiscal year for trends.
- ORCID coverage is very low, so researcher identity resolution relies on name
  and institution matching.
- Some institutions have no province, which drives the `Unknown` geography bucket.

## 11. What the data can and cannot say

**Can say**

- Which funders, institutions, categories and provinces account for the
  observed award value, with explicit evidence levels.
- How the observed series changes over time and how concentrated it is.
- Which projects have more than one funder or more than one institution.

**Cannot say**

- Total Canadian cybersecurity research spending. CFI, NRC's own site, several
  provincial programs and industry sources are blocked or publish no
  award-level data.
- Like-for-like funder comparisons without accounting for amount type.
- Causal effects of federal cyber strategies; the data is observational.
- A complete researcher census; name ambiguity and low ORCID coverage remain.

## 12. Reproduce

```powershell
python main.py analysis
```

This writes the report and the CSV tables under `reports/analysis/`. Raw source
files and the SQLite database are not committed; rebuild them with
`python main.py full` (funding collectors) and `python main.py discovery`
(discovery-only sources).

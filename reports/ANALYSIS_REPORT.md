# Canadian Cybersecurity Research Funding — Analysis Report

Generated: 2026-11-27 22:52 UTC

Database snapshot: **4,739 projects**, **12,138 award records**,
**6,057 researchers**, **765 institutions**,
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
| Projects | 4,739 |
| Award records | 12,138 |
| Preferred award rows used in totals | 11,544 |
| Researchers | 6,057 |
| Institutions | 765 |
| Partnerships | 2,239 |
| Research centres (discovery) | 2 |
| Preferred-award total | CAD 1,247,650,299.74 |
| Level A total (official first-party records) | CAD 1,238,905,643.74 |
| Level B total (derived FRQ labels) | CAD 8,744,656.00 |

Level A records alone drive definitive rankings. Level B records are shown
separately and are **not** mixed into the Level A total.

## 2. What the data covers

| Source group | Sources | Projects | Award_Records | Amount (CAD) | Share (%) |
|---|---|---|---|---|---|
| A | 3 | 4,163 | 11,433 | 827,066,736.02 | 66.29 |
| E | 1 | 417 | 460 | 362,023,174.31 | 29.02 |
| C | 1 | 81 | 81 | 49,815,733.41 | 3.99 |
| B | 1 | 78 | 164 | 8,744,656.00 | 0.70 |

Only sources with at least one collected project are shown. The full 38-source
registry, including blocked and discovery-only sources, is in
`reports/SCRAPER_STATUS_REPORT.md` and `data/exports/SOURCE_INVENTORY.xlsx`.

Sources with collected awards (all evidence levels, including Level B FRQ):

| Source_ID | Funder | Projects | Award_Records | Amount (CAD) | Share (%) |
|---|---|---|---|---|---|
| nserc | Natural Sciences and Engineering Research Council of Canada | 3,080 | 9,001 | 610,901,011.11 | 48.96 |
| gc_grants | Government of Canada proactive disclosure - grants and contributions | 430 | 460 | 362,023,174.31 | 29.02 |
| cihr | Canadian Institutes of Health Research | 304 | 313 | 120,684,959.11 | 9.67 |
| sshrc | Social Sciences and Humanities Research Council of Canada | 769 | 1,553 | 95,480,765.80 | 7.65 |
| ncc | National Cybersecurity Consortium | 81 | 81 | 49,815,733.41 | 3.99 |
| frq | Fonds de recherche du Québec | 78 | 136 | 8,744,656.00 | 0.70 |

## 3. Funding over time

Fiscal years 2026 and 2027 contain only partial or forward-committed records and are **not** comparable with complete years.

| Fiscal_Year | Amount (CAD) | Award_Records | Projects | Share (%) |
|---|---|---|---|---|
| 2018 | 68,364,490.77 | 643 | 629 | 5.52 |
| 2019 | 133,074,434.70 | 662 | 635 | 10.74 |
| 2020 | 74,173,628.39 | 732 | 710 | 5.99 |
| 2021 | 70,850,129.88 | 717 | 699 | 5.72 |
| 2022 | 110,801,013.64 | 869 | 834 | 8.94 |
| 2023 | 139,618,966.86 | 939 | 914 | 11.27 |
| 2024 | 234,170,551.56 | 1,036 | 981 | 18.90 |
| 2025 | 147,911,370.55 | 971 | 919 | 11.94 |
| 2026 | 19,856,788.79 | 36 | 35 | 1.60 |
| 2027 | 10,000.00 | 1 | 1 | 0.00 |

Indexed series (2000 = 100) and year-over-year growth:

| Fiscal_Year | Amount (CAD) | YoY (%) | Index (2000=100) |
|---|---|---|---|
| 2016 | 22,540,092.96 | 14.18 | 1,059.14 |
| 2017 | 38,830,990.86 | 72.28 | 1,824.64 |
| 2018 | 68,364,490.77 | 76.06 | 3,212.40 |
| 2019 | 133,074,434.70 | 94.65 | 6,253.07 |
| 2020 | 74,173,628.39 | -44.26 | 3,485.37 |
| 2021 | 70,850,129.88 | -4.48 | 3,329.20 |
| 2022 | 110,801,013.64 | 56.39 | 5,206.46 |
| 2023 | 139,618,966.86 | 26.01 | 6,560.59 |
| 2024 | 234,170,551.56 | 67.72 | 11,003.50 |
| 2025 | 147,911,370.55 | -36.84 | 6,950.25 |
| 2026 | 19,856,788.79 | -86.58 | 933.06 |
| 2027 | 10,000.00 | -99.95 | 0.47 |

The series mixes annual expenditures (NSERC, SSHRC, CIHR payments) with total
commitments (NCC, GC agreements, CIHR totals). It is a consistent sum of the
best available figure per project, not an inflation-adjusted or like-for-like
comparison.

## 4. Funders and amount types

| Source_ID | Funder | Projects | Award_Records | Amount (CAD) | Share (%) |
|---|---|---|---|---|---|
| nserc | Natural Sciences and Engineering Research Council of Canada | 3,080 | 9,001 | 610,901,011.11 | 49.31 |
| gc_grants | Government of Canada proactive disclosure - grants and contributions | 430 | 460 | 362,023,174.31 | 29.22 |
| cihr | Canadian Institutes of Health Research | 304 | 313 | 120,684,959.11 | 9.74 |
| sshrc | Social Sciences and Humanities Research Council of Canada | 769 | 1,553 | 95,480,765.80 | 7.71 |
| ncc | National Cybersecurity Consortium | 81 | 81 | 49,815,733.41 | 4.02 |

FRQ (Level B, derived labels) is excluded from this Level A table and appears
only in the all-level coverage table above.

| Amount_Type | Amount (CAD) | Award_Records | Projects | Share (%) |
|---|---|---|---|---|
| expenditure | 610,901,011.11 | 9,001 | 3,080 | 49.31 |
| agreement_value | 362,023,174.31 | 460 | 430 | 29.22 |
| total_awarded | 120,684,959.11 | 313 | 304 | 9.74 |
| payment | 95,480,765.80 | 1,553 | 769 | 7.71 |
| committed | 49,815,733.41 | 81 | 81 | 4.02 |

Annual expenditures and total commitments cannot be added as if they were the
same measure. The amount-type table makes the composition explicit.

## 5. Categories

| Category | Key | Projects | Award_Records | Amount (CAD) | Share (%) |
|---|---|---|---|---|---|
| Other Emerging Cybersecurity Topics | emerging | 668 | 1,294 | 440,670,234.82 | 35.57 |
| Privacy and Data Protection | privacy_data_protection | 1,236 | 3,040 | 236,734,286.45 | 19.11 |
| Secure Communications | secure_communications | 275 | 709 | 125,225,488.33 | 10.11 |
| Cryptography | cryptography | 689 | 2,267 | 110,778,885.20 | 8.94 |
| Security Awareness and Social Engineering | awareness_social_engineering | 296 | 530 | 60,574,081.47 | 4.89 |
| Artificial Intelligence and Cybersecurity | ai_cybersecurity | 72 | 134 | 36,437,295.50 | 2.94 |
| Cybercrime | cybercrime | 167 | 303 | 30,416,584.00 | 2.46 |
| Network Security | network_security | 202 | 612 | 28,092,015.33 | 2.27 |
| Malware Detection | malware | 169 | 316 | 26,469,141.94 | 2.14 |
| Identity and Access Management | identity_access | 139 | 364 | 19,380,954.71 | 1.56 |
| Critical Infrastructure Security | critical_infrastructure | 99 | 252 | 19,273,749.95 | 1.56 |
| Software and Application Security | software_app_security | 108 | 294 | 17,903,330.33 | 1.45 |

`emerging` is a residual bucket for projects that match cybersecurity language
but not a specific sub-category; it should not be read as a technology area.

Category totals over time are exported to `reports/analysis/category_trends.csv`.

## 6. Institutions and concentration

| Institution | Province | Type | Projects | Award_Records | Amount (CAD) | Share (%) |
|---|---|---|---|---|---|---|
| University of Waterloo | Ontario | university | 449 | 1,351 | 141,124,046.71 | 11.50 |
| University of Toronto | Ontario | university | 412 | 940 | 88,829,970.93 | 7.24 |
| Concordia University | Quebec | university | 134 | 378 | 75,971,183.00 | 6.19 |
| University of Ottawa | Ontario | university | 244 | 646 | 52,501,784.00 | 4.28 |
| Mastercard Technologies Canada ULC | British Columbia | company | 1 | 1 | 49,000,000.00 | 3.99 |
| University of British Columbia | British Columbia | university | 279 | 622 | 47,243,715.39 | 3.85 |
| PUC DISTRIBUTION INC. | Ontario | company | 5 | 5 | 45,105,382.00 | 3.68 |
| Nokia Canada Inc. | Ontario | company | 1 | 1 | 40,000,000.00 | 3.26 |
| Dalhousie University | Nova Scotia | university | 103 | 267 | 36,554,299.50 | 2.98 |
| Université de Montréal | Quebec | university | 98 | 287 | 36,481,476.83 | 2.97 |
| University of Calgary | Alberta | university | 185 | 579 | 33,102,780.15 | 2.70 |
| McGill University | Quebec | university | 148 | 359 | 28,504,139.82 | 2.32 |
| Canadian Institute for Advanced Research | Ontario | research_centre | 1 | 1 | 27,000,000.00 | 2.20 |
| Polytechnique Montréal | Quebec | university | 95 | 281 | 24,855,855.50 | 2.03 |
| Carleton University | Ontario | university | 172 | 536 | 24,738,947.83 | 2.02 |

Institution concentration across 516 funded institutions:

| Metric | Value |
|---|---|
| Total attributed | CAD 1,227,339,323.70 |
| HHI (0–1) | 0.0367 |
| Gini (0 = equal) | 0.9000 |
| Top-10 share | 49.93% |

Multi-institution projects split their amount equally across linked
institutions, so institution totals are additive with the overall total.

## 7. Geography

| Province | Amount (CAD) | Award_Records | Projects | Share (%) |
|---|---|---|---|---|
| Ontario | 619,082,770.12 | 5,930 | 2,274 | 50.44 |
| Quebec | 256,986,092.13 | 2,262 | 888 | 20.94 |
| British Columbia | 143,476,515.08 | 1,404 | 582 | 11.69 |
| Alberta | 70,854,730.32 | 964 | 358 | 5.77 |
| Nova Scotia | 41,232,585.15 | 347 | 137 | 3.36 |
| Outside Canada | 26,341,144.53 | 136 | 66 | 2.15 |
| Unknown | 24,627,316.96 | 47 | 39 | 2.01 |
| New Brunswick | 18,627,830.17 | 217 | 98 | 1.52 |
| Manitoba | 9,435,038.12 | 267 | 83 | 0.77 |
| Saskatchewan | 8,707,996.61 | 223 | 81 | 0.71 |
| Newfoundland and Labrador | 5,376,802.51 | 147 | 52 | 0.44 |
| Prince Edward Island | 1,382,367.00 | 23 | 10 | 0.11 |
| Other / unrecognised | 1,206,135.00 | 47 | 22 | 0.10 |
| Northwest Territories | 2,000.00 | 1 | 1 | 0.00 |

Province labels are canonicalised (`ON` → Ontario, `Qu?bec` → Quebec).
Institutions outside Canada are grouped as **Outside Canada**; values that
cannot be mapped to a province are grouped as **Other / unrecognised** rather
than guessed. `Unknown` is a large bucket because some funders do not publish
an institution province.

Province concentration across displayed groups:

| Metric | Value |
|---|---|
| HHI (0–1) | 0.3176 |
| Gini (0 = equal) | 0.7460 |
| Top-3 share | 83.07% |

## 8. Researchers

| Name | Institution | Projects | Amount (CAD) | Share (%) |
|---|---|---|---|---|
| Dean, Charmaine | University of Waterloo | 2 | 30,016,556.50 | 18.71 |
| Barker, Andrew | University of Waterloo | 1 | 18,033,146.50 | 11.24 |
| Bérubé, Dominique | Concordia University | 1 | 13,071,606.88 | 8.15 |
| Evans, Tim | Concordia University | 1 | 13,071,606.88 | 8.15 |
| Concordia University | Concordia University | 1 | 13,071,606.88 | 8.15 |
| Diamantoudi, Effrosyni | Concordia University | 1 | 13,071,606.88 | 8.15 |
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
| Toronto Metropolitan University | McMaster University | 2 | 245,250.00 |
| University of Regina | University of Calgary | 2 | 217,540.00 |
| Concordia University | McGill University | 2 | 240,347.50 |
| Dalhousie University | University of Ottawa | 2 | 269,257.50 |
| Université de Sherbrooke | Polytechnique Montréal | 2 | 260,874.00 |
| McGill University | Université de Montréal | 2 | 71,271.50 |
| Toronto Metropolitan University | University of Ottawa | 2 | 110,560.00 |
| Saint Mary's University | University of Manitoba | 1 | 38,250.00 |
| University of Lethbridge | University of Waterloo | 1 | 42,500.00 |

## 10. Data quality

| Field | Total | Missing | Missing (%) |
|---|---|---|---|
| Project title missing | 4,739 | 0 | 0.00 |
| Project start date missing | 4,739 | 3,933 | 82.99 |
| Project has no institution link | 4,739 | 32 | 0.68 |
| Project has no researcher link | 4,739 | 498 | 10.51 |
| Award amount missing | 12,138 | 0 | 0.00 |
| Award fiscal year missing | 12,138 | 0 | 0.00 |
| Award grant identifier missing | 12,138 | 866 | 7.13 |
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

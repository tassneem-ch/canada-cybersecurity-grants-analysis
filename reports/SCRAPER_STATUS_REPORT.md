# Scraper Status Report

Generated: 2026-11-25 18:42 UTC

| Group | Source | Registry status | Collector | Implemented | Last run | Records kept | Why / last message |
|---|---|---|---|---|---|---|---|
| A | NSERC | integrated | scrapers.nserc_scraper | yes | partial | 12746 | Award database web UI is JS/AJAX and anti-bot protected; bulk open-data files provide equivalent coverage. Amounts are fiscal-year expenditures, not necessarily total award value. |
| A | SSHRC | integrated | scrapers.sshrc_scraper | yes | success | 3825 | sshrc-crsh.gc.ca now returns 404 for /opendata paths and intermittently resets connections; the awards-search page is dynamic. Internet Archive snapshots used and recorded as evidence URLs. |
| A | CIHR | integrated | scrapers.cihr_scraper | yes | success | 1259 | Includes amounts paid, total awarded, and multi-year commitments in separate columns; approved awards are distinguished from expenditures by amount_type. One archive workbook duplicates 2000-01..2022-23. |
| A | CFI | partial | scrapers.discovery | yes | partial | 0 | CFI funded-projects dashboard is behind Cloudflare and returns HTTP 403; the public homepage was checked. No CFI award records were collected. Availability probe: HTTP 200 for https://www.innovation.ca/. |
| B | FRQ | integrated | scrapers.frq_scraper | yes | success | 136 | Open datasets start in 2018; earlier competition results exist only as HTML/PDF announcements. FRQSC title/description fields may be partly redacted for ethics/privacy. |
| B | OCI | partial | scrapers.discovery | yes | partial | 0 | No award-level funding dataset is published by this source. It is retained for discovery/context only. Availability probe: HTTP 200 for https://www.oc-innovation.ca/. |
| B | Alberta Innovates | partial | scrapers.discovery | yes | partial | 0 | No award-level funding dataset is published by this source. It is retained for discovery/context only. Availability probe: HTTP 200 for https://albertainnovates.ca/. |
| B | Innovate BC | partial | scrapers.discovery | yes | partial | 0 | No award-level funding dataset is published by this source. It is retained for discovery/context only. Availability probe: HTTP 200 for https://innovatebc.ca/. |
| B | Saskatchewan Innovation and Opportunity Fund / Innovation Saskatchewan | partial | scrapers.discovery | yes | blocked | 0 | No award-level funding dataset is published by this source. It is retained for discovery/context only. Access blocked: HTTP 403 for https://innovationsask.ca/. |
| B | Research Manitoba | partial | scrapers.discovery | yes | blocked | 0 | No award-level funding dataset is published by this source. It is retained for discovery/context only. Access blocked: HTTP 403 for https://researchmanitoba.ca/. |
| B | Research Nova Scotia | partial | scrapers.discovery | yes | partial | 0 | No award-level funding dataset is published by this source. It is retained for discovery/context only. Availability probe: HTTP 200 for https://researchns.ca/. |
| B | New Brunswick Innovation Foundation | partial | scrapers.discovery | yes | partial | 0 | No award-level funding dataset is published by this source. It is retained for discovery/context only. Availability probe: HTTP 200 for https://nbif.ca/. |
| B | Yukon Government / Yukon Research Centre | partial | scrapers.discovery | yes | blocked | 0 | No award-level funding dataset is published by this source. It is retained for discovery/context only. Access blocked: HTTP 403 for https://yukon.ca/en/research. |
| B | Government of Northwest Territories research programs | partial | scrapers.discovery | yes | partial | 0 | No award-level funding dataset is published by this source. It is retained for discovery/context only. Availability probe: HTTP 200 for https://www.gov.nt.ca/en/services/research. |
| B | Nunavut Research Institute | partial | scrapers.discovery | yes | partial | 0 | No award-level funding dataset is published by this source. It is retained for discovery/context only. Availability probe: HTTP 200 for https://www.nri.nu.ca/. |
| C | NCC-CNC | integrated | scrapers.ncc_scraper | yes | success | 81 | Tables list recipient, collaborators and committed funds; project descriptions are separate headings/tables. Some projects list total consortium commitment rather than per-partner amounts. |
| C | CSIN | integrated | scrapers.csin_scraper | yes | success | 81 | CSIN has no separate project database; attribution recorded on NCC projects without duplicating them |
| C | NRC | partial | scrapers.discovery | yes | blocked | 0 | nrc.canada.ca returns HTTP 403 to automated clients. NRC grants and contributions are captured through the Government of Canada proactive disclosure API (gc_grants) where they are disclosed. Access blocked: HTTP 403 for https://nrc.canada.c |
| D | Canadian university faculty and research-centre registry | partial | scrapers.discovery | yes | success | 2 | 2 research centres registered from official institute pages. Faculty/centre pages are discovery-only and publish no award values. |
| D | Canadian Institute for Cybersecurity (University of New Brunswick) | partial | scrapers.discovery | yes | success | 1 | Registered Canadian Institute for Cybersecurity (https://www.unb.ca/cic/); page returned HTTP 200. People/project pages are discovery-only and publish no award values. |
| D | Cybersecurity and Privacy Institute (University of Waterloo) | partial | scrapers.discovery | yes | success | 1 | Registered Cybersecurity and Privacy Institute (https://uwaterloo.ca/cybersecurity-privacy-institute/); page returned HTTP 200. People/project pages are discovery-only and publish no award values. |
| E | CCCS | partial | scrapers.discovery | yes | partial | 0 | CCCS publishes program and guidance pages, not an award-level research funding database. Availability probe: HTTP 200 for https://www.cyber.gc.ca/en. |
| E | CSE | partial | scrapers.discovery | yes | partial | 0 | CSE publishes announcements and partnerships, not award-level research funding records. Availability probe: HTTP 200 for https://www.cse-cst.gc.ca/en. |
| E | ISED | partial | scrapers.discovery | yes | partial | 0 | ISED program spending is not necessarily academic research funding; federal grants and contributions are captured via gc_grants. Availability probe failed: RuntimeError: Request failed after 1 attempts: https://ised-isde.canada.ca/: server  |
| E | PS | partial | scrapers.discovery | yes | partial | 0 | Public Safety publishes contracts and contribution agreements, not research awards; disclosed federal agreements are captured via gc_grants. Availability probe: HTTP 200 for https://www.publicsafety.gc.ca/. |
| E | DRDC | partial | scrapers.discovery | yes | partial | 0 | DRDC defence procurement and contract data is often redacted and is not a research-award dataset; disclosed agreements are captured via gc_grants. Availability probe: HTTP 200 for https://www.canada.ca/en/defence-research-development.html. |
| E | Provincial and territorial governments | partial | scrapers.discovery | yes | partial | 0 | Provincial and territorial award-level data is published inconsistently; only explicitly disclosed amounts are recorded. |
| E | Government of Canada proactive disclosure - grants and contributions | integrated | scrapers.government_scraper | yes | success | 299 | 1127 unique agreement records; 0 query failures |
| F | Cisco Canada | partial | scrapers.discovery | yes | partial | 0 | No award-level funding dataset is published by this source. It is retained for discovery/context only. Availability probe: HTTP 200 for https://www.cisco.com/c/en_ca/index.html. |
| F | IBM Canada | partial | scrapers.discovery | yes | partial | 0 | No award-level funding dataset is published by this source. It is retained for discovery/context only. Availability probe: HTTP 200 for https://www.ibm.com/ca-en. |
| F | Fortinet | partial | scrapers.discovery | yes | blocked | 0 | No award-level funding dataset is published by this source. It is retained for discovery/context only. robots.txt disallows the probe: robots.txt disallows https://www.fortinet.com/corporate/about-us/partners. |
| F | TELUS | partial | scrapers.discovery | yes | blocked | 0 | No award-level funding dataset is published by this source. It is retained for discovery/context only. Access blocked: HTTP 403 for https://www.telus.com/en. |
| F | Bell Canada | partial | scrapers.discovery | yes | partial | 0 | No award-level funding dataset is published by this source. It is retained for discovery/context only. Availability probe: HTTP 200 for https://www.bell.ca/. |
| F | Rogers Cybersecure Catalyst (Toronto Metropolitan University) | partial | scrapers.discovery | yes | blocked | 0 | No award-level funding dataset is published by this source. It is retained for discovery/context only. Access blocked: HTTP 403 for https://www.cybersecurecatalyst.ca/. |
| F | Other Canadian and international technology companies with Canadian academic partnerships | partial | scrapers.discovery | yes | success | 0 | 1062 distinct partner names already discovered from NSERC partner records and NCC collaborator lists. Industry contributions are usually undisclosed, so no award values are created or imputed. |
| ACADEMIC | OpenAlex | partial | scrapers.discovery | yes | blocked | 0 | OpenAlex refused access (HTTP 401 for https://api.openalex.org/works). The shared free API budget may be exhausted; set OPENALEX_API_KEY to use a personal key. No records collected and no awards created. |
| ACADEMIC | ORCID | partial | scrapers.discovery | yes | blocked | 0 | ORCID's public API disallows automated access in robots.txt; no ORCID lookups were performed. Existing ORCIDs from official award records are retained. |
| ACADEMIC | Crossref | partial | scrapers.discovery | yes | success | 14 | 100 Crossref works; 278 author records; 14 existing researchers enriched. No awards created. |

**How to read this report**

- `integrated` sources have a funding collector that persists award-level records.
- `partial` sources are collected for discovery/context only, or are blocked. Discovery collectors never create awards and never contribute to funding totals.
- `Implemented = yes` means the configured collector module exists; `no` means the source is documented but has no collector.
- `not run` means no collection attempt has been recorded yet. The *Why* column gives the registry limitation for those sources.
- `blocked` means access was actively refused (HTTP 403, robots.txt or a CAPTCHA).

Runs are incremental and resumable: every processed asset is recorded in `ingest_state`
with its SHA-256 hash, so re-running a collector skips unchanged files.
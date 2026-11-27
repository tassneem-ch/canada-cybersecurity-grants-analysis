# Collection Report

Generated: 2026-11-27 22:51 UTC

Coverage is reported for every source in `config/sources.json`, including sources that
could not be integrated. A source is only marked *integrated* when records were persisted.

| Group | Source | Status | Projects | Amount (CAD) | Limitations |
|---|---|---|---|---|---|
| A | NSERC | integrated | 3092 | 610,901,011 | Award database web UI is JS/AJAX and anti-bot protected; bulk open-data files provide equivalent coverage. Amounts are fiscal-year expenditures, not necessarily total award value. |
| A | SSHRC | integrated | 767 | 95,480,766 | sshrc-crsh.gc.ca now returns 404 for /opendata paths and intermittently resets connections; the awards-search page is dynamic. Internet Archive snapshots used and recorded as evidence URLs. |
| A | CIHR | integrated | 304 | 120,684,959 | Includes amounts paid, total awarded, and multi-year commitments in separate columns; approved awards are distinguished from expenditures by amount_type. One archive workbook duplicates 2000-01..2022-23. |
| A | CFI | partial | 0 | 0 | CFI funded-projects dashboard returned HTTP 403 (Cloudflare) and has no public bulk API found. Only public HTML pages (past competitions, news, research stories) are collectable. Infrastructure awards are not automatically treated as cybersecurity research. |
| B | FRQ | integrated | 78 | 8,744,656 | Open datasets start in 2018; earlier competition results exist only as HTML/PDF announcements. FRQSC title/description fields may be partly redacted for ethics/privacy. |
| B | OCI | partial | 0 | 0 | Award-level recipient/value data is sparse and mostly described in news releases. Values recorded only when explicitly disclosed. |
| B | Alberta Innovates | partial | 0 | 0 | No consolidated historical award API. Many announcements omit amounts. |
| B | Innovate BC | partial | 0 | 0 | No public award-level bulk dataset identified. |
| B | Saskatchewan Innovation and Opportunity Fund / Innovation Saskatchewan | partial | 0 | 0 | No award-level open dataset identified; amounts rarely disclosed. |
| B | Research Manitoba | partial | 0 | 0 | Results published as PDF/HTML lists; no API. |
| B | Research Nova Scotia | partial | 0 | 0 | Project pages provide descriptions but not always amounts or identifiers. |
| B | New Brunswick Innovation Foundation | partial | 0 | 0 | Investment amounts often confidential; only disclosed values collected. |
| B | Yukon Government / Yukon Research Centre | partial | 0 | 0 | No cybersecurity-specific research funding identified; territorial research programs are small and rarely cyber-focused. |
| B | Government of Northwest Territories research programs | partial | 0 | 0 | No cybersecurity research funding stream identified. |
| B | Nunavut Research Institute | partial | 0 | 0 | No cybersecurity research grants identified; licensing records are not funding awards. |
| C | NCC-CNC | integrated | 81 | 49,815,733 | Tables list recipient, collaborators and committed funds; project descriptions are separate headings/tables. Some projects list total consortium commitment rather than per-partner amounts. |
| C | CSIN | integrated | 0 | 0 | CSIN is the program under which the National Cybersecurity Consortium awards projects; those records are collected by the NCC collector. No separate CSIN project database exists. |
| C | NRC | partial | 0 | 0 | Direct site blocked (403). Only disclosed grant/contribution records and cached public pages are usable. |
| D | Canadian university faculty and research-centre registry | partial | 0 | 0 | Discovery source: university and research-centre pages are used for researcher/centre discovery only. No award-level dataset is published, so no funding totals are derived. |
| D | Canadian Institute for Cybersecurity (University of New Brunswick) | partial | 0 | 0 | Institute pages list people and projects but rarely publish award values; used for discovery, not for funding totals. |
| D | Cybersecurity and Privacy Institute (University of Waterloo) | partial | 0 | 0 | Institute pages list affiliated researchers and news but not award values; used for discovery, not for funding totals. |
| E | CCCS | partial | 0 | 0 | CCCS does not publish an award-level research funding database. Pages are used for program and partnership discovery, not as grant records. |
| E | CSE | partial | 0 | 0 | Most operational and procurement data is not public. Only explicitly announced partnerships/research are recorded. |
| E | ISED | partial | 0 | 0 | Program spending is not necessarily academic research funding; record types are separated. |
| E | PS | partial | 0 | 0 | Contract and contribution data are distinguished from research grants. |
| E | DRDC | partial | 0 | 0 | Defence procurement data is often redacted; contracts are tagged as contracts, not grants. |
| E | Provincial and territorial governments | partial | 0 | 0 | Award-level data is published inconsistently; only explicit amounts are recorded. |
| E | Government of Canada proactive disclosure - grants and contributions | integrated | 417 | 362,023,174 | Full CSV is ~2.4 GB (about 1.38 million rows including amendments); `python main.py gc-bulk` streams and filters it locally. Search mode reads only the first page per keyword/year because robots.txt disallows `page=`. Amendments are collapsed to the latest amendment number. Records include grants, contributions and other transfer payments, not only research grants. |
| F | Cisco Canada | partial | 0 | 0 | Financial contributions usually undisclosed. |
| F | IBM Canada | partial | 0 | 0 | Contribution amounts generally undisclosed. |
| F | Fortinet | partial | 0 | 0 | Values rarely disclosed. |
| F | TELUS | partial | 0 | 0 | Values rarely disclosed. |
| F | Bell Canada | partial | 0 | 0 | Values rarely disclosed. |
| F | Rogers Cybersecure Catalyst (Toronto Metropolitan University) | partial | 0 | 0 | Program and partnership pages do not publish a project-level funding dataset; training and commercialisation programs are out of scope for research-award totals. |
| F | Other Canadian and international technology companies with Canadian academic partnerships | partial | 0 | 0 | Partner names are discovered from NSERC partner records and NCC collaborator lists. Contributions are usually undisclosed and are never imputed. |
| ACADEMIC | OpenAlex | partial | 0 | 0 | Publication and author metadata only. Used for potential researcher enrichment; it does not establish grant funding. |
| ACADEMIC | ORCID | partial | 0 | 0 | Public ORCID records only. Matching is by name and affiliation and is never asserted without a confident match. |
| ACADEMIC | Crossref | partial | 0 | 0 | Publication metadata only; no funding inference. |

## Notes

- Amounts are preferred-award totals (committed/total award values where published,
  otherwise annual payments). Different amount types are never summed together.
- `partial` means the source is reachable but coverage is incomplete (blocked dashboard,
  missing historical files, or only aggregate disclosure).
- Undisclosed amounts are blank, never zero.
# Data Quality Report

Generated: 2026-11-25 18:42 UTC

## Totals

| Metric | Value |
|---|---|
| Projects | 4585 |
| Award records | 11970 |
| Projects without any award amount | 0 |
| Fiscal year range | 1991–2027 |

## Verification levels

| Level | Projects |
|---|---|
| A | 4507 |
| B | 78 |

Level A records alone are used in definitive rankings; B/C records are exported in the
`Unverified_Records` sheet.

## Cybersecurity categories

| Category | Projects |
|---|---|
| privacy_data_protection | 1235 |
| cryptography | 690 |
| emerging | 607 |
| awareness_social_engineering | 314 |
| secure_communications | 277 |
| network_security | 201 |
| malware | 172 |
| cybercrime | 162 |
| authentication | 148 |
| identity_access | 139 |
| critical_infrastructure | 103 |
| software_app_security | 103 |
| iot_security | 99 |
| ai_cybersecurity | 69 |
| intrusion_detection | 59 |
| post_quantum | 51 |
| governance_policy | 47 |
| ics_security | 29 |
| blockchain_security | 16 |
| cloud_security | 14 |
| distributed_systems_security | 14 |
| ml_security | 14 |
| digital_forensics | 11 |
| human_centric | 11 |

## Review queue

| Entity | Open items |
|---|---|
| project | 503 |
| researcher | 846 |

## Deduplication

| Decision | Pairs |
|---|---|
| auto_merge | 853 |
| review | 1901 |

## Known limitations

- FRQ publishes no project titles; labels are derived from program and research-object
  fields and flagged as Level B.
- CIHR publishes both paid and total-awarded columns; NSERC and SSHRC publish annual
  expenditures. The export prefers totals and never adds the two.
- CFI’s dashboard is behind Cloudflare and returns HTTP 403; no CFI awards were collected.
- NRC and some provincial/industry sources publish only proactive-disclosure or
  aggregate information and are recorded as partial.
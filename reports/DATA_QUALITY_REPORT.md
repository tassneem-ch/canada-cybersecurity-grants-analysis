# Data Quality Report

Generated: 2026-11-27 22:51 UTC

## Totals

| Metric | Value |
|---|---|
| Projects | 4739 |
| Award records | 12138 |
| Projects without any award amount | 0 |
| Fiscal year range | 1991–2027 |

## Verification levels

| Level | Projects |
|---|---|
| A | 4661 |
| B | 78 |

Level A records alone are used in definitive rankings; B/C records are exported in the
`Unverified_Records` sheet.

## Cybersecurity categories

| Category | Projects |
|---|---|
| privacy_data_protection | 1252 |
| cryptography | 693 |
| emerging | 685 |
| awareness_social_engineering | 317 |
| secure_communications | 280 |
| network_security | 203 |
| cybercrime | 174 |
| malware | 171 |
| authentication | 150 |
| identity_access | 139 |
| software_app_security | 108 |
| iot_security | 103 |
| critical_infrastructure | 101 |
| ai_cybersecurity | 72 |
| intrusion_detection | 60 |
| post_quantum | 58 |
| governance_policy | 51 |
| ics_security | 39 |
| blockchain_security | 17 |
| cloud_security | 14 |
| distributed_systems_security | 14 |
| ml_security | 14 |
| digital_forensics | 13 |
| human_centric | 11 |

## Review queue

| Entity | Open items |
|---|---|
| project | 511 |
| researcher | 846 |

## Deduplication

| Decision | Pairs |
|---|---|
| auto_merge | 867 |
| review | 1911 |

## Known limitations

- FRQ publishes no project titles; labels are derived from program and research-object
  fields and flagged as Level B.
- CIHR publishes both paid and total-awarded columns; NSERC and SSHRC publish annual
  expenditures. The export prefers totals and never adds the two.
- CFI’s dashboard is behind Cloudflare and returns HTTP 403; no CFI awards were collected.
- NRC and some provincial/industry sources publish only proactive-disclosure or
  aggregate information and are recorded as partial.
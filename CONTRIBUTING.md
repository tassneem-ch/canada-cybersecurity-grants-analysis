# Contributing

Thanks for helping improve the Canada Cybersecurity Grants and Funds Analysis.

## Development setup

```powershell
python -m venv .venv
.\.venv\Scripts\Activate.ps1
pip install -r requirements.txt
python -m pytest -q
```

Analysis work additionally uses:

```powershell
pip install -r requirements-analysis.txt
```

## Data policy

- **Do not commit raw source files or the SQLite database.** They are large and
  reproducible with the collectors.
- Do commit small fixtures, labels, notebooks, reports and published workbook
  snapshots under `data/exports/`.
- Never commit credentials, tokens, `.env` files or private data.
- Never fabricate, impute or “fill in” an undisclosed funding amount.
- Preserve original English/French titles and the source URL for every record.

## Code style

- Python 3.12, type hints where practical, `from __future__ import annotations`.
- Keep collectors polite: robots.txt, crawl delays, retries and caching.
- Add or update tests for behaviour changes.
- Prefer small, focused commits with a clear message.

## Pull requests

1. Describe the change and the data source it affects.
2. Include tests or a reproducible notebook.
3. Update `README.md`, `ROADMAP.md` or `docs/` when behaviour or scope changes.
4. Confirm `python -m pytest -q` passes.

## Reporting data issues

Open an issue with:

- source and year;
- project/award identifier if available;
- what is wrong (amount, title, institution, duplicate);
- the evidence URL.

Do not paste large raw datasets into issues.

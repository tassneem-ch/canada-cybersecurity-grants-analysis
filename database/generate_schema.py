"""Generate database/schema.sql (PostgreSQL DDL) from the SQLAlchemy models."""
from __future__ import annotations

import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))

from sqlalchemy.dialects import postgresql
from sqlalchemy.schema import CreateIndex, CreateTable

from database.models import Base

OUT = Path(__file__).resolve().parents[1] / "database" / "schema.sql"

HEADER = """-- Canadian Cybersecurity Research Funding Database
-- PostgreSQL 13+ schema generated from database/models.py
-- Runtime default is SQLite; set DATABASE_URL=postgresql+psycopg2://... to use this schema.
-- All tables are normalised: projects are never stored as one flat row.

BEGIN;

"""

FOOTER = """
COMMIT;
"""


def main() -> None:
    dialect = postgresql.dialect()
    statements = [HEADER]
    for table in Base.metadata.sorted_tables:
        statements.append(str(CreateTable(table).compile(dialect=dialect)).strip() + ";\n")
        for index in table.indexes:
            statements.append(str(CreateIndex(index).compile(dialect=dialect)).strip() + ";\n")
    statements.append(FOOTER)
    OUT.write_text("\n".join(statements), encoding="utf-8")
    print(f"wrote {OUT}")


if __name__ == "__main__":
    main()

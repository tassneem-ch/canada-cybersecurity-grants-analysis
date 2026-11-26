"""Add awards.component_key and normalise NSERC amount types.

Early NSERC collection encoded the installment label inside ``amount_type``
(for example ``expenditure_installment_inst:1``).  That broke financial
aggregation because the value was no longer a recognised payment type.  This
migration stores the installment in the dedicated ``component_key`` column and
sets every NSERC row to ``amount_type='expenditure'``.

It is idempotent: running it again only fills missing values.
"""
from __future__ import annotations

from sqlalchemy import inspect, text

from database.connection import get_engine

PREFIX = "expenditure_installment_"


def main() -> None:
    engine = get_engine()
    inspector = inspect(engine)
    columns = {c["name"] for c in inspector.get_columns("awards")}
    with engine.begin() as conn:
        if "component_key" not in columns:
            conn.execute(text("ALTER TABLE awards ADD COLUMN component_key VARCHAR(200)"))
            print("added awards.component_key")
        updated = conn.execute(text(
            """
            UPDATE awards
               SET component_key = substr(amount_type, :cut)
             WHERE source_id = 'nserc'
               AND amount_type LIKE :prefix
               AND (component_key IS NULL OR component_key = '')
            """
        ), {"cut": len(PREFIX) + 1, "prefix": PREFIX + "%"}).rowcount
        normalised = conn.execute(text(
            "UPDATE awards SET amount_type = 'expenditure' "
            "WHERE source_id = 'nserc' AND amount_type LIKE 'expenditure%'"
        )).rowcount
    print(f"component_key filled: {updated}")
    print(f"amount_type normalised: {normalised}")


if __name__ == "__main__":
    main()

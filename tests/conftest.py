import sys
from pathlib import Path

import pytest
from sqlalchemy import create_engine
from sqlalchemy.orm import sessionmaker

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from database.models import Base  # noqa: E402
from database.repository import Repository  # noqa: E402


@pytest.fixture()
def repo():
    engine = create_engine("sqlite://", future=True)
    Base.metadata.create_all(engine)
    Session = sessionmaker(bind=engine, expire_on_commit=False, future=True)
    session = Session()
    repository = Repository(session)
    repository.sync_sources()
    session.commit()
    try:
        yield repository
    finally:
        session.close()

import os

os.environ["DATABASE_URL"] = "sqlite:///./test.db"

import pytest

import app.models  # noqa: F401  (registers the tables)
from app.database import Base, engine


@pytest.fixture(autouse=True)
def clean_database():
    """Give every test an empty database."""
    Base.metadata.drop_all(engine)
    Base.metadata.create_all(engine)
    yield
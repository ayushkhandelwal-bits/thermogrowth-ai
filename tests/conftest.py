import os
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))


@pytest.fixture(scope="session")
def temp_db(tmp_path_factory):
    """Build an isolated SQLite database for the test session."""
    path = tmp_path_factory.mktemp("db") / "test.db"
    os.environ["DATABASE_URL"] = f"sqlite:///{path.as_posix()}"
    from database import db_manager as db
    from database.seed_data import build_database
    from src.data_generator import GenConfig

    db.reset_engine()
    build_database(GenConfig(seed=7))
    yield db
    db.reset_engine()
    os.environ.pop("DATABASE_URL", None)


@pytest.fixture(scope="session")
def model(temp_db):
    from src import analytics as an

    return an.build_model(temp_db.read_all())

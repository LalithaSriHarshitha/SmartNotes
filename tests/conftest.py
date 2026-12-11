import os
import sys
from pathlib import Path

import pytest
from fastapi.testclient import TestClient

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from smart_notes.classifier import MODEL_PATH  # noqa: E402


def pytest_sessionstart(session):
    if not MODEL_PATH.exists():
        pytest.exit("No trained model. Run `python train.py` before `pytest`.", returncode=1)


# Version 4: tests that use the database run once on SQLite and, when
# SMART_NOTES_TEST_DATABASE_URL is set, once more on PostgreSQL. Use a database
# meant for tests (postgres_local.py creates "smartnotes_test"): its tables are
# dropped before every test.
PG_URL = os.environ.get("SMART_NOTES_TEST_DATABASE_URL")
BACKENDS = ["sqlite"] + (["postgres"] if PG_URL else [])


def pytest_configure(config):
    config.addinivalue_line("markers", "sqlite_only: test of SQLite-specific behaviour")


def _reset_postgres():
    import psycopg
    with psycopg.connect(PG_URL, autocommit=True) as con:
        con.execute("DROP TABLE IF EXISTS notes, sessions, login_attempts, users CASCADE")


@pytest.fixture(params=BACKENDS)
def backend(request):
    if request.param == "postgres" and request.node.get_closest_marker("sqlite_only"):
        pytest.skip("SQLite-specific test")
    return request.param


@pytest.fixture
def db_path(tmp_path, monkeypatch, backend):
    """Each test gets its own empty database, never the real storage/notes.db."""
    path = tmp_path / "notes.db"
    monkeypatch.setenv("SMART_NOTES_DB", str(path))
    monkeypatch.delenv("SMART_NOTES_DATABASE_URL", raising=False)
    if backend == "postgres":
        _reset_postgres()
        monkeypatch.setenv("SMART_NOTES_DATABASE_URL", PG_URL)
    return path


@pytest.fixture
def db(db_path):
    """The test's database (SQLite or PostgreSQL), opened the way the app opens it."""
    from smart_notes.db import open_database
    database = open_database()
    yield database
    if hasattr(database, "close"):
        database.close()


@pytest.fixture
def client(db_path):
    from app import app
    with TestClient(app) as c:  # `with` runs startup, which loads the model
        yield c


def login_headers(client, username="alice", password="Password1!") -> dict:
    """Register (if needed) and log in; return the Authorization header."""
    client.post("/api/register", json={"username": username, "password": password})
    r = client.post("/api/login", json={"username": username, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


@pytest.fixture
def auth(client):
    return login_headers(client)

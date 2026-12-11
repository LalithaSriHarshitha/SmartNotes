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


@pytest.fixture
def db_path(tmp_path, monkeypatch):
    """Each test gets its own empty database, never the real storage/notes.db."""
    path = tmp_path / "notes.db"
    monkeypatch.setenv("SMART_NOTES_DB", str(path))
    return path


@pytest.fixture
def client(db_path):
    from app import app
    with TestClient(app) as c:  # `with` runs startup, which loads the model
        yield c


def login_headers(client, username="alice", password="password123") -> dict:
    """Register (if needed) and log in; return the Authorization header."""
    client.post("/api/register", json={"username": username, "password": password})
    r = client.post("/api/login", json={"username": username, "password": password})
    assert r.status_code == 200, r.text
    return {"Authorization": f"Bearer {r.json()['token']}"}


@pytest.fixture
def auth(client):
    return login_headers(client)

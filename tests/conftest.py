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
def store_path(tmp_path, monkeypatch):
    """Each test gets its own empty notes file, never the real storage/notes.json."""
    path = tmp_path / "notes.json"
    monkeypatch.setenv("SMART_NOTES_STORE", str(path))
    return path


@pytest.fixture
def client(store_path):
    from app import app
    with TestClient(app) as c:  # `with` runs startup, which loads the model
        yield c

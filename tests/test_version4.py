"""Version 4: category corrections, login rate limiting, server identity, retraining gate.

The API tests run on SQLite and, when configured, on PostgreSQL (see conftest.py)."""
import shutil

import pytest

from conftest import login_headers
from smart_notes.auth import MAX_FAILED_LOGINS
from smart_notes.classifier import MODEL_PATH, NoteClassifier
from smart_notes.data import load_train, load_validation


# ---------------------------------------------------------------- corrections
def test_user_can_correct_a_category(client, auth):
    # A hard note the model gets wrong (Shopping, predicted Study); the test does not
    # depend on that: it corrects to whichever category the model did not choose.
    note = client.post("/api/notes", json={"text": "Compare prices for a second-hand textbook online."},
                       headers=auth).json()
    assert note["corrected"] is False
    target = "Shopping" if note["category"] != "Shopping" else "Study"
    fixed = client.patch(f"/api/notes/{note['id']}", json={"category": target}, headers=auth).json()
    assert fixed["category"] == target and fixed["corrected"] is True and fixed["uncertain"] is False
    filtered = client.get("/api/notes", params={"category": target}, headers=auth).json()
    assert note["id"] in [n["id"] for n in filtered]                    # filters use the correction


def test_correction_keeps_the_models_original_guess(client, auth, db):
    from smart_notes.store import NoteStore
    note = client.post("/api/notes", json={"text": "File income tax returns by July"}, headers=auth).json()
    client.patch(f"/api/notes/{note['id']}", json={"category": "Study"}, headers=auth)
    client.patch(f"/api/notes/{note['id']}", json={"category": "Money"}, headers=auth)   # changed mind
    assert NoteStore(db).corrections() == [{"text": "File income tax returns by July", "category": "Money",
                                            "predicted_category": note["category"]}]


def test_correction_rules(client, auth):
    note = client.post("/api/notes", json={"text": "Buy milk"}, headers=auth).json()
    assert client.patch(f"/api/notes/{note['id']}", json={"category": "Food"}, headers=auth).status_code == 422
    assert client.patch("/api/notes/U9999", json={"category": "Money"}, headers=auth).status_code == 404
    bob = login_headers(client, "bob")
    assert client.patch(f"/api/notes/{note['id']}", json={"category": "Money"}, headers=bob).status_code == 404
    assert client.patch(f"/api/notes/{note['id']}", json={"category": "Money"}).status_code == 401


# ---------------------------------------------------------------- rate limiting
def _login(client, password, headers=None):
    return client.post("/api/login", json={"username": "alice", "password": password}, headers=headers or {})


def test_repeated_wrong_passwords_are_blocked(client):
    client.post("/api/register", json={"username": "alice", "password": "Password1!"})
    for _ in range(MAX_FAILED_LOGINS):
        assert _login(client, "Wrong-pass1!").status_code == 401
    blocked = _login(client, "Password1!")            # even the right password, for now
    assert blocked.status_code == 429
    assert int(blocked.headers["Retry-After"]) > 0


def test_a_successful_login_resets_the_count(client):
    client.post("/api/register", json={"username": "alice", "password": "Password1!"})
    for _ in range(MAX_FAILED_LOGINS - 1):
        _login(client, "Wrong-pass1!")
    assert _login(client, "Password1!").status_code == 200
    for _ in range(MAX_FAILED_LOGINS - 1):
        _login(client, "Wrong-pass1!")
    assert _login(client, "Password1!").status_code == 200


def test_limit_is_per_address_behind_a_trusted_proxy(client, monkeypatch):
    client.post("/api/register", json={"username": "alice", "password": "Password1!"})
    attacker = {"X-Forwarded-For": "203.0.113.9"}
    # Not trusted: a client could fake the header, so it is ignored -> same key for everyone.
    for _ in range(MAX_FAILED_LOGINS):
        _login(client, "Wrong-pass1!", attacker)
    assert _login(client, "Password1!", {"X-Forwarded-For": "198.51.100.7"}).status_code == 429
    # Behind the load balancer (trusted): the real user at another address can still log in.
    monkeypatch.setenv("SMART_NOTES_TRUST_PROXY", "1")
    for _ in range(MAX_FAILED_LOGINS):
        _login(client, "Wrong-pass1!", attacker)
    assert _login(client, "Password1!", attacker).status_code == 429
    assert _login(client, "Password1!", {"X-Forwarded-For": "198.51.100.7"}).status_code == 200


# ---------------------------------------------------------------- server identity
def test_every_response_says_which_server_answered(client, backend):
    r = client.get("/health")
    assert r.headers["X-Served-By"] == r.json()["instance"]
    assert r.json()["version"] == 4 and r.json()["database"] == backend


# ---------------------------------------------------------------- retraining gate
@pytest.fixture
def model_copy(tmp_path):
    from smart_notes.embeddings import try_load
    if try_load() is None:
        pytest.skip("retraining the embedding classifier needs the embedding model")
    path = tmp_path / "classifier.joblib"
    shutil.copy2(MODEL_PATH, path)
    return path


def test_harmful_corrections_are_not_deployed(model_copy):
    from retrain import retrain
    before = model_copy.read_bytes()
    # 40 training notes deliberately given a wrong category (bad or malicious feedback),
    # each sent 3 times. (Sent once, the embedding model learns only ~3% of them and
    # stays at 1.000 on validation, so there is nothing for the gate to catch.)
    wrong = {"Study": "Shopping", "Money": "Travel", "Travel": "Study", "Shopping": "Money"}
    rows = [{"text": t + suffix, "category": wrong[c]}
            for t, c in load_train().sample(40, random_state=0).itertuples(index=False)
            for suffix in (" please", " asap", " soon")]
    report = retrain(rows, model_path=model_copy)
    assert report["candidate"]["macro_f1"] < report["current"]["macro_f1"]
    assert report["deployed"] is False
    assert model_copy.read_bytes() == before                      # the model file was not touched


def test_corrections_that_copy_validation_notes_are_ignored(model_copy):
    from retrain import retrain
    val = load_validation().iloc[0]
    report = retrain([{"text": val["text"], "category": val["category"]}], save=False, model_path=model_copy)
    assert report["skipped_validation_overlap"] == 1 and report["used"] == 0


def test_a_candidate_that_is_not_worse_is_deployed_with_a_backup(model_copy):
    from retrain import retrain
    # Corrections that agree with the training data cannot make the model worse.
    rows = [{"text": t, "category": c} for t, c in load_train().head(3).itertuples(index=False)]
    report = retrain(rows, model_path=model_copy)
    assert report["candidate"]["macro_f1"] >= report["current"]["macro_f1"]
    assert report["deployed"] is True
    assert (model_copy.parent / "classifier.previous.joblib").exists()
    NoteClassifier.load(model_copy).predict("Buy milk")           # the new file loads and predicts


# ---------------------------------------------------------------- SQLite -> PostgreSQL
def test_copy_sqlite_to_postgres_keeps_accounts_and_notes(tmp_path, monkeypatch):
    from conftest import PG_URL, _reset_postgres
    if not PG_URL:
        pytest.skip("PostgreSQL not configured (SMART_NOTES_TEST_DATABASE_URL)")
    from fastapi.testclient import TestClient
    from migrate_sqlite_to_postgres import copy
    from smart_notes.db import Database, PostgresDatabase

    # 1. some data in SQLite, through the app
    monkeypatch.delenv("SMART_NOTES_DATABASE_URL", raising=False)
    monkeypatch.setenv("SMART_NOTES_DB", str(tmp_path / "old.db"))
    from app import app
    with TestClient(app) as c:
        h = login_headers(c, "alice")
        note = c.post("/api/notes", json={"text": "next week trip to goa"}, headers=h).json()
        c.patch(f"/api/notes/{note['id']}", json={"category": "Travel"}, headers=h)
        login_headers(c, "bob")

    # 2. copy it
    _reset_postgres()
    target = PostgresDatabase(PG_URL)
    try:
        assert copy(Database(tmp_path / "old.db"), target) == {"users": 2, "sessions": 2, "notes": 1}
        with pytest.raises(SystemExit):
            copy(Database(tmp_path / "old.db"), target)           # never copies twice
    finally:
        target.close()

    # 3. the same login token, notes and search work on PostgreSQL; new IDs continue
    monkeypatch.setenv("SMART_NOTES_DATABASE_URL", PG_URL)
    with TestClient(app) as c:
        notes = c.get("/api/notes", headers=h).json()
        assert [(n["id"], n["category"], n["corrected"]) for n in notes] == [(note["id"], "Travel", True)]
        assert c.get("/api/search", params={"q": "travelling"}, headers=h).status_code == 200
        assert c.post("/api/notes", json={"text": "Buy milk"}, headers=h).json()["id"] == "U0002"
        assert c.post("/api/register", json={"username": "carol", "password": "Password1!"}).status_code == 201


@pytest.mark.parametrize("path", ["/", "/login", "/register", "/app"])
def test_page_addresses_serve_the_web_app(client, path):
    """The React app (static/, built from frontend/) is served at each page address."""
    r = client.get(path)
    assert r.status_code == 200
    assert '<div id="root">' in r.text


def test_unknown_addresses_are_still_404(client):
    assert client.get("/no-such-page").status_code == 404
    assert client.get("/api/no-such-route").status_code == 404

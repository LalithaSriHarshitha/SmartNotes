"""Version 2: accounts, sessions, and keeping users' notes apart."""
import pytest

from conftest import login_headers
from smart_notes.auth import hash_password, verify_password


def test_password_is_hashed_not_stored(client, db):
    client.post("/api/register", json={"username": "alice", "password": "Password1!"})
    with db.connect() as con:
        stored = con.execute("SELECT password_hash FROM users").fetchone()[0]
    assert "Password1!" not in stored and stored.startswith("pbkdf2_sha256$")


def test_hash_and_verify():
    h = hash_password("secret-pass")
    assert verify_password("secret-pass", h)
    assert not verify_password("wrong-pass", h)
    assert hash_password("secret-pass") != h  # random salt each time


def test_register_rules(client):
    ok = "Password1!"
    assert client.post("/api/register", json={"username": "bob", "password": ok}).status_code == 201
    assert client.post("/api/register", json={"username": "BOB", "password": ok}).status_code == 409
    assert client.post("/api/register", json={"username": "x", "password": ok}).status_code == 400
    assert client.post("/api/register", json={"username": "a b c", "password": ok}).status_code == 400
    assert client.post("/api/register", json={"username": 5, "password": ok}).status_code == 422


@pytest.mark.parametrize("weak, missing", [
    ("Pa1!", "at least 8 characters"),
    ("password1!", "one capital letter"),
    ("PASSWORD1!", "one small letter"),
    ("Password!!", "one number"),
    ("Password12", "one special character"),
])
def test_weak_passwords_are_rejected_with_the_reason(client, weak, missing):
    r = client.post("/api/register", json={"username": "carol", "password": weak})
    assert r.status_code == 400
    assert missing in r.json()["detail"]


def test_profile_shows_name_join_date_and_note_counts(client):
    r = client.post("/api/register", json={"username": "asha", "password": "Password1!",
                                           "display_name": "  Asha   Rao "})
    assert r.status_code == 201 and r.json()["display_name"] == "Asha Rao"
    headers = login_headers(client, "asha")
    client.post("/api/notes/load-starter", headers=headers)
    me = client.get("/api/me", headers=headers).json()
    assert me["username"] == "asha" and me["display_name"] == "Asha Rao"
    assert me["created_at"][:4].isdigit()
    assert me["notes"] == 12 == sum(me["by_category"].values())
    assert set(me["by_category"]) == {"Study", "Money", "Travel", "Shopping"}
    assert me["active_sessions"] == 1


def test_display_name_is_optional_and_limited(client):
    r = client.post("/api/register", json={"username": "noname", "password": "Password1!"})
    assert r.status_code == 201 and r.json()["display_name"] == ""
    long_name = {"username": "longname", "password": "Password1!", "display_name": "x" * 51}
    assert client.post("/api/register", json=long_name).status_code == 422


@pytest.mark.sqlite_only
def test_old_database_gets_display_name_column(backend, tmp_path):
    """A Version 2 database made before display_name existed keeps working."""
    import sqlite3
    from smart_notes.db import Database
    path = tmp_path / "old.db"
    con = sqlite3.connect(path)
    con.execute("CREATE TABLE users (id INTEGER PRIMARY KEY AUTOINCREMENT, username TEXT NOT NULL UNIQUE "
                "COLLATE NOCASE, password_hash TEXT NOT NULL, next_note_id INTEGER NOT NULL DEFAULT 1, "
                "created_at TEXT NOT NULL)")
    con.execute("INSERT INTO users (username, password_hash, created_at) VALUES ('old', 'x', '2026-12-01')")
    con.commit(); con.close()
    Database(path)
    row = sqlite3.connect(path).execute("SELECT username, display_name FROM users").fetchone()
    assert row == ("old", "")


def test_wrong_password_and_unknown_user_give_same_error(client):
    client.post("/api/register", json={"username": "alice", "password": "Password1!"})
    wrong = client.post("/api/login", json={"username": "alice", "password": "nope-nope"})
    unknown = client.post("/api/login", json={"username": "nobody", "password": "nope-nope"})
    assert wrong.status_code == unknown.status_code == 401
    assert wrong.json() == unknown.json()


@pytest.mark.parametrize("headers", [{}, {"Authorization": "Bearer not-a-real-token"}, {"Authorization": "Basic abc"}])
def test_notes_require_login(client, headers):
    assert client.get("/api/notes", headers=headers).status_code == 401
    assert client.post("/api/notes", json={"text": "Buy milk"}, headers=headers).status_code == 401
    assert client.get("/api/search", params={"q": "milk"}, headers=headers).status_code == 401


def test_classify_needs_no_login(client):
    assert client.post("/classify", json={"text": "Buy milk"}).status_code == 200


def test_logout_ends_the_session(client, auth):
    assert client.get("/api/me", headers=auth).status_code == 200
    assert client.post("/api/logout", headers=auth).status_code == 200
    assert client.get("/api/me", headers=auth).status_code == 401


def test_users_cannot_see_or_change_each_others_notes(client):
    alice = login_headers(client, "alice")
    bob = login_headers(client, "bob")
    client.post("/api/notes/load-starter", headers=alice)
    secret = client.post("/api/notes", json={"text": "Pay the hospital bill"}, headers=alice).json()

    assert client.get("/api/notes", headers=bob).json() == []
    assert client.get("/api/search", params={"q": "hospital bill"}, headers=bob).json()["results"] == []
    assert client.delete(f"/api/notes/{secret['id']}", headers=bob).status_code == 404
    assert secret in client.get("/api/notes", headers=alice).json()

    # each user has their own ID sequence and their own copy of the starter notes
    assert client.post("/api/notes", json={"text": "Buy pens"}, headers=bob).json()["id"] == "U0001"
    assert client.post("/api/notes/load-starter", headers=bob).json()["added"] == 12

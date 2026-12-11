"""Version 2: accounts, sessions, and keeping users' notes apart."""
import pytest

from conftest import login_headers
from smart_notes.auth import hash_password, verify_password


def test_password_is_hashed_not_stored(db_path, client):
    client.post("/api/register", json={"username": "alice", "password": "password123"})
    import sqlite3
    stored = sqlite3.connect(db_path).execute("SELECT password_hash FROM users").fetchone()[0]
    assert "password123" not in stored and stored.startswith("pbkdf2_sha256$")


def test_hash_and_verify():
    h = hash_password("secret-pass")
    assert verify_password("secret-pass", h)
    assert not verify_password("wrong-pass", h)
    assert hash_password("secret-pass") != h  # random salt each time


def test_register_rules(client):
    assert client.post("/api/register", json={"username": "bob", "password": "password123"}).status_code == 201
    assert client.post("/api/register", json={"username": "BOB", "password": "password123"}).status_code == 409
    assert client.post("/api/register", json={"username": "x", "password": "password123"}).status_code == 400
    assert client.post("/api/register", json={"username": "carol", "password": "short"}).status_code == 400
    assert client.post("/api/register", json={"username": "a b c", "password": "password123"}).status_code == 400
    assert client.post("/api/register", json={"username": 5, "password": "password123"}).status_code == 422


def test_wrong_password_and_unknown_user_give_same_error(client):
    client.post("/api/register", json={"username": "alice", "password": "password123"})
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

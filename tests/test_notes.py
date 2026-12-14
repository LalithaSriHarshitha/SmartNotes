from smart_notes.auth import UserStore
from smart_notes.classifier import NoteClassifier
from smart_notes.db import open_database
from smart_notes.store import NoteStore


def test_saved_note_survives_reload(db):
    model = NoteClassifier.load()
    user = UserStore(db).register("alice", "Password1!")
    note = NoteStore(db).add(user["id"], "Call grandma this weekend.", model)
    fresh = open_database()  # fresh objects, as after a restart
    try:
        reloaded = NoteStore(fresh).get(user["id"], note["id"])
    finally:
        if hasattr(fresh, "close"):
            fresh.close()
    assert reloaded == note
    assert reloaded["uncertain"] is True


def test_add_and_reload_through_api(client, auth):
    r = client.post("/api/notes", json={"text": "Flight to Delhi is booked for Monday morning."}, headers=auth)
    assert r.status_code == 201
    note = r.json()
    assert note["id"].startswith("U") and note["category"] == "Travel"
    assert note in client.get("/api/notes", headers=auth).json()


def test_edited_note_is_reclassified_kept_after_restart_and_searchable(client, auth):
    from app import app
    from fastapi.testclient import TestClient
    note = client.post("/api/notes", json={"text": "Flight to Delhi is booked for Monday morning."},
                       headers=auth).json()
    assert note["category"] == "Travel" and note["uncertain"] is False
    client.patch(f"/api/notes/{note['id']}", json={"category": "Money"}, headers=auth)  # a correction...

    new_text = "Call grandma this weekend."  # matches no category well -> uncertain
    r = client.put(f"/api/notes/{note['id']}", json={"text": new_text}, headers=auth)
    assert r.status_code == 200, r.text
    expected = client.post("/classify", json={"text": new_text}).json()
    edited = r.json()
    assert edited["id"] == note["id"] and edited["text"] == new_text
    assert edited["category"] == expected["category"] and edited["uncertain"] is expected["uncertain"] is True
    assert edited["corrected"] is False  # ...about the old text is dropped
    assert client.put("/api/notes/U9999", json={"text": new_text}, headers=auth).status_code == 404

    with TestClient(app) as restarted:  # startup runs again and reopens the database
        assert restarted.get("/api/notes", headers=auth).json() == [edited]
        found = restarted.get("/api/search", params={"q": new_text}, headers=auth).json()
        assert note["id"] in [n["id"] for n in found["results"]]


def test_empty_note_is_rejected(client, auth):
    assert client.post("/api/notes", json={"text": "  "}, headers=auth).status_code == 422
    assert client.get("/api/notes", headers=auth).json() == []


def test_load_starter_twice_creates_no_duplicates(client, auth):
    first = client.post("/api/notes/load-starter", headers=auth).json()
    second = client.post("/api/notes/load-starter", headers=auth).json()
    assert first == {"added": 12, "total": 12}
    assert second == {"added": 0, "total": 12}
    ids = [n["id"] for n in client.get("/api/notes", headers=auth).json()]
    assert sorted(ids) == [f"N{i:03d}" for i in range(1, 13)]


def test_user_ids_never_reuse_starter_ids(client, auth):
    client.post("/api/notes/load-starter", headers=auth)
    ids = {client.post("/api/notes", json={"text": f"Buy item {i}"}, headers=auth).json()["id"] for i in range(3)}
    assert ids == {"U0001", "U0002", "U0003"}


def test_user_ids_not_reused_after_delete(client, auth):
    a = client.post("/api/notes", json={"text": "Buy shoes"}, headers=auth).json()["id"]
    assert client.delete(f"/api/notes/{a}", headers=auth).status_code == 200
    b = client.post("/api/notes", json={"text": "Buy socks"}, headers=auth).json()["id"]
    assert a != b


def test_filter_by_category(client, auth):
    client.post("/api/notes/load-starter", headers=auth)
    study = client.get("/api/notes", params={"category": "Study"}, headers=auth).json()
    assert study and all(n["category"] == "Study" for n in study)
    client.post("/api/notes", json={"text": "Call grandma this weekend."}, headers=auth)
    uncertain = client.get("/api/notes", params={"category": "Uncertain"}, headers=auth).json()
    assert [n["id"] for n in uncertain] == ["U0001"]
    assert client.get("/api/notes", params={"category": "Nonsense"}, headers=auth).status_code == 400


def test_search_finds_saved_note(client, auth):
    client.post("/api/notes/load-starter", headers=auth)
    results = client.get("/api/search", params={"q": "hotel"}, headers=auth).json()["results"]
    assert results[0]["id"] == "N007"
    assert "Jaipur" in results[0]["text"]


def test_search_with_no_good_match_returns_nothing(client, auth):
    client.post("/api/notes/load-starter", headers=auth)
    body = client.get("/api/search", params={"q": "feed the dog"}, headers=auth).json()
    assert body["results"] == [] and body["message"]


def test_search_cache_never_returns_stale_results(client, auth):
    """Version 2 caches the search index; a new or deleted note must show up immediately."""
    client.post("/api/notes/load-starter", headers=auth)
    assert client.get("/api/search", params={"q": "passport renewal"}, headers=auth).json()["results"] == []
    new = client.post("/api/notes", json={"text": "Passport renewal appointment"}, headers=auth).json()
    hits = client.get("/api/search", params={"q": "passport renewal"}, headers=auth).json()["results"]
    assert hits[0]["id"] == new["id"]
    client.delete(f"/api/notes/{new['id']}", headers=auth)
    hits = client.get("/api/search", params={"q": "passport renewal"}, headers=auth).json()["results"]
    assert new["id"] not in [h["id"] for h in hits]

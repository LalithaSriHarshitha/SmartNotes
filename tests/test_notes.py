from smart_notes.classifier import NoteClassifier
from smart_notes.store import NoteStore


def test_saved_note_survives_reload(store_path):
    model = NoteClassifier.load()
    note = NoteStore(store_path).add("Call grandma this weekend.", model)
    reloaded = NoteStore(store_path).get(note["id"])  # a fresh store, as after a restart
    assert reloaded == note
    assert reloaded["uncertain"] is True


def test_add_and_reload_through_api(client):
    r = client.post("/api/notes", json={"text": "Flight to Delhi is booked for Monday morning."})
    assert r.status_code == 201
    note = r.json()
    assert note["id"].startswith("U") and note["category"] == "Travel"
    assert note in client.get("/api/notes").json()


def test_empty_note_is_rejected(client):
    assert client.post("/api/notes", json={"text": "  "}).status_code == 422
    assert client.get("/api/notes").json() == []


def test_load_starter_twice_creates_no_duplicates(client):
    first = client.post("/api/notes/load-starter").json()
    second = client.post("/api/notes/load-starter").json()
    assert first == {"added": 12, "total": 12}
    assert second == {"added": 0, "total": 12}
    ids = [n["id"] for n in client.get("/api/notes").json()]
    assert sorted(ids) == [f"N{i:03d}" for i in range(1, 13)]


def test_user_ids_never_reuse_starter_ids(client):
    client.post("/api/notes/load-starter")
    ids = {client.post("/api/notes", json={"text": f"Buy item {i}"}).json()["id"] for i in range(3)}
    assert ids == {"U0001", "U0002", "U0003"}


def test_user_ids_not_reused_after_delete(client):
    a = client.post("/api/notes", json={"text": "Buy shoes"}).json()["id"]
    client.delete(f"/api/notes/{a}")
    b = client.post("/api/notes", json={"text": "Buy socks"}).json()["id"]
    assert a != b


def test_filter_by_category(client):
    client.post("/api/notes/load-starter")
    study = client.get("/api/notes", params={"category": "Study"}).json()
    assert study and all(n["category"] == "Study" for n in study)
    assert client.get("/api/notes", params={"category": "Nonsense"}).status_code == 400


def test_search_finds_saved_note(client):
    client.post("/api/notes/load-starter")
    results = client.get("/api/search", params={"q": "hotel"}).json()["results"]
    assert results[0]["id"] == "N007"
    assert "Jaipur" in results[0]["text"]


def test_search_with_no_good_match_returns_nothing(client):
    client.post("/api/notes/load-starter")
    body = client.get("/api/search", params={"q": "feed the dog"}).json()
    assert body["results"] == [] and body["message"]

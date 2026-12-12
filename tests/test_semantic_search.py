"""Version 3: semantic search (sentence embeddings)."""
import numpy as np
import pytest

from smart_notes.embeddings import DIM, try_load

pytestmark = pytest.mark.skipif(try_load() is None, reason="embedding model not available")


def search(client, auth, q):
    r = client.get("/api/search", params={"q": q}, headers=auth)
    assert r.status_code == 200
    return r.json()


def test_health_reports_semantic_search(client):
    assert client.get("/health").json()["search"] == "semantic"


def test_finds_notes_that_share_no_words_with_the_query(client, auth):
    client.post("/api/notes/load-starter", headers=auth)
    body = search(client, auth, "landlord")
    assert body["approach"] == "semantic"
    assert body["results"][0]["id"] == "N010"          # "The rent is due on the 1st of next month."
    assert search(client, auth, "send back a faulty item")["results"][0]["id"] == "N008"


def test_travelling_finds_the_goa_trip(client, auth):
    """The example that started Version 3: Version 2 returned nothing."""
    goa = client.post("/api/notes", json={"text": "next week trip to goa"}, headers=auth).json()
    body = search(client, auth, "travelling")
    shown = [r["id"] for r in body["results"] + body["related"]]
    assert goa["id"] in shown


def test_unrelated_query_returns_no_strong_results(client, auth):
    client.post("/api/notes/load-starter", headers=auth)
    body = search(client, auth, "go for a run")
    assert body["results"] == []
    assert all(r["score"] <= 0.30 for r in body["related"])


def test_related_results_are_weaker_than_matches(client, auth):
    client.post("/api/notes/load-starter", headers=auth)
    body = search(client, auth, "travelling")
    assert body["results"] or body["related"]
    assert all(r["score"] > 0.30 for r in body["results"])
    assert all(0.20 < r["score"] <= 0.30 for r in body["related"])


def test_embedding_is_saved_with_each_note(client, auth, db):
    client.post("/api/notes", json={"text": "Buy a phone charger"}, headers=auth)
    client.post("/api/notes/load-starter", headers=auth)
    with db.connect() as con:
        blobs = [bytes(r[0]) if r[0] is not None else None for r in con.execute("SELECT embedding FROM notes")]
    assert len(blobs) == 13 and all(b is not None and len(b) == DIM * 4 for b in blobs)
    v = np.frombuffer(blobs[0], dtype=np.float32)
    assert abs(np.linalg.norm(v) - 1) < 1e-3              # normalised: cosine = dot product


def test_notes_without_embeddings_are_filled_in_on_first_search(client, auth, db):
    """Notes saved by Version 2, or by tools run without the model, still work."""
    client.post("/api/notes", json={"text": "Book a hotel in Goa"}, headers=auth)
    with db.transaction() as con:
        con.execute("UPDATE notes SET embedding = NULL")
    assert search(client, auth, "accommodation")["results"][0]["text"] == "Book a hotel in Goa"
    with db.connect() as con:
        assert con.execute("SELECT COUNT(*) FROM notes WHERE embedding IS NULL").fetchone()[0] == 0


def test_users_cannot_find_each_others_notes(client):
    from conftest import login_headers
    alice, bob = login_headers(client, "alice"), login_headers(client, "bob")
    client.post("/api/notes", json={"text": "next week trip to goa"}, headers=alice)
    body = search(client, bob, "travelling")
    assert body["results"] == [] and body["related"] == []


def test_falls_back_to_hybrid_search_when_switched_off(db_path, monkeypatch):
    from fastapi.testclient import TestClient
    from app import app
    from conftest import login_headers
    monkeypatch.setenv("SMART_NOTES_SEARCH", "hybrid")
    with TestClient(app) as c:
        assert c.get("/health").json()["search"] == "hybrid"
        auth = login_headers(c)
        c.post("/api/notes/load-starter", headers=auth)
        body = c.get("/api/search", params={"q": "hotel"}, headers=auth).json()
        assert body["approach"] == "hybrid" and body["results"][0]["id"] == "N007"
        assert body["related"] == []


def test_onnx_gives_the_same_vectors_as_pytorch():
    """Render runs the model with ONNX (no PyTorch); the classifier was trained on
    PyTorch vectors, so the two must agree."""
    pytest.importorskip("sentence_transformers")
    pytest.importorskip("onnxruntime")
    from smart_notes.embeddings import Embedder, OnnxEmbedder
    texts = ["Pay my electricity bill tomorrow.", "travelling", "Buy ₹500 of rice",
             "I must reach the railway station by 10 AM.", "word " * 400]  # longer than 256 tokens
    a, b = Embedder().encode(texts), OnnxEmbedder().encode(texts)
    assert a.shape == b.shape == (len(texts), DIM)
    assert np.allclose(a, b, atol=1e-4)

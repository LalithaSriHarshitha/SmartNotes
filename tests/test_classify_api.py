import pytest

LABELS = {"Study", "Money", "Travel", "Shopping"}


def test_classify_normal_note(client):
    r = client.post("/classify", json={"text": "Pay my electricity bill tomorrow."})
    assert r.status_code == 200
    body = r.json()
    assert body["category"] in LABELS
    assert isinstance(body["uncertain"], bool)
    assert body["category"] == "Money"


def test_classify_is_deterministic(client):
    text = "Revise Python loops before Friday."
    assert client.post("/classify", json={"text": text}).json() == client.post("/classify", json={"text": text}).json()


def test_classify_accepts_1000_chars_and_non_ascii(client):
    r = client.post("/classify", json={"text": ("Move ₹2,000 into savings. " * 40)[:1000]})
    assert r.status_code == 200
    assert r.json()["category"] in LABELS


def test_out_of_scope_note_is_uncertain(client):
    r = client.post("/classify", json={"text": "Call grandma this weekend."})
    assert r.status_code == 200
    assert r.json()["uncertain"] is True


@pytest.mark.parametrize("body", [
    b'{"text": ""}',
    b'{"text": "   "}',
    b'{"note": "Pay rent"}',
    b'{"text": 42}',
    b'{"text": null}',
    b'{"text": ["a"]}',
    b'{"text": ',
    b'not json at all',
])
def test_classify_rejects_invalid_input(client, body):
    r = client.post("/classify", content=body, headers={"Content-Type": "application/json"})
    assert 400 <= r.status_code < 500
    # the server keeps working afterwards
    assert client.post("/classify", json={"text": "Book a train to Pune."}).status_code == 200

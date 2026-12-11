"""Version 4: the load balancer, tested with pretend app servers (no network)."""
import httpx
import pytest
from starlette.testclient import TestClient

from balancer import create_app

A, B = "http://server-a", "http://server-b"


def make_client(handler):
    app = create_app([A, B])
    app.state.balancer.client = httpx.AsyncClient(transport=httpx.MockTransport(handler))
    return TestClient(app), app.state.balancer


def healthy_servers(down=(), fail_during=()):
    seen = []

    def handler(request: httpx.Request) -> httpx.Response:
        server = f"{request.url.scheme}://{request.url.host}"
        if server in down:
            raise httpx.ConnectError("connection refused", request=request)
        if request.url.path == "/health":
            return httpx.Response(200, json={"status": "ok"})
        if server in fail_during:
            raise httpx.ReadError("server crashed", request=request)
        seen.append((server, request.method, request.url.path, request.headers.get("x-forwarded-for"),
                     request.content))
        return httpx.Response(201, json={"served_by": server}, headers={"X-Served-By": server})
    return handler, seen


def test_requests_take_turns():
    handler, seen = healthy_servers()
    client, balancer = make_client(handler)
    with client:
        answers = [client.post("/api/notes", json={"text": f"note {i}"}).json()["served_by"] for i in range(4)]
    assert sorted(answers) == [A, A, B, B]
    assert answers[0] != answers[1]                                # alternates
    assert balancer.served == {A: 2, B: 2}


def test_request_is_forwarded_unchanged_with_the_client_address():
    handler, seen = healthy_servers()
    client, _ = make_client(handler)
    with client:
        r = client.post("/api/notes?x=1", json={"text": "Buy milk"}, headers={"Authorization": "Bearer t"})
    assert r.status_code == 201 and r.headers["X-Served-By"] in (A, B)
    server, method, path, forwarded, body = seen[0]
    assert (method, path) == ("POST", "/api/notes") and b"Buy milk" in body
    assert forwarded == "testclient"


def test_a_server_that_is_down_is_skipped():
    handler, seen = healthy_servers(down={A})
    client, balancer = make_client(handler)
    with client:
        answers = {client.get("/api/notes").json()["served_by"] for _ in range(4)}
        status = client.get("/balancer/status").json()["backends"]
    assert answers == {B}
    assert [s["healthy"] for s in status] == [False, True]


def test_no_server_available_gives_503():
    handler, _ = healthy_servers(down={A, B})
    client, _ = make_client(handler)
    with client:
        assert client.get("/api/notes").status_code == 503


def test_a_request_that_fails_midway_is_not_sent_twice():
    """The server may already have saved the note: resending could save it twice."""
    handler, seen = healthy_servers(fail_during={A})
    client, balancer = make_client(handler)
    with client:
        balancer._next = iter([0] * 10)                               # always start with server A
        r = client.post("/api/notes", json={"text": "Pay rent"})
    assert r.status_code == 502
    assert seen == []                                                # B never got it

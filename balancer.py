"""A small round-robin load balancer (Version 4).

    python balancer.py --port 8000 --backend http://127.0.0.1:8001 --backend http://127.0.0.1:8002

(cluster.py starts the app servers and this balancer together.)

Every request goes to the next healthy app server in turn ("round robin"), so
the work is shared. This only works because the app servers are *stateless*:
notes, accounts and login sessions are all in the shared PostgreSQL database,
so any server can answer any request, and a login made through one server is
valid on all of them.

Failures:
- Every 2 seconds the balancer calls /health on each server. A server that
  does not answer is skipped until it answers again.
- If a server cannot be reached when a request is sent (connection refused),
  the request is sent to the next server instead. That is safe because the
  request never arrived. If a server fails *during* a request, the balancer
  answers 502 and does not resend it: the server may already have saved the
  note, and sending it again could save it twice.

In production this job is done by nginx, HAProxy or a cloud load balancer;
this ~100-line version shows the idea and runs anywhere Python does.
"""
from __future__ import annotations

import argparse
import asyncio
import itertools
import socket
from contextlib import asynccontextmanager

import httpx
import uvicorn
from starlette.applications import Starlette
from starlette.requests import Request
from starlette.responses import JSONResponse, Response
from starlette.routing import Route

HEALTH_INTERVAL = 2.0     # seconds between health checks
# Headers that describe one connection, not the request; never forwarded.
HOP_BY_HOP = {"connection", "keep-alive", "proxy-authenticate", "proxy-authorization", "te", "trailers",
              "transfer-encoding", "upgrade", "host", "content-length", "content-encoding"}


class Balancer:
    def __init__(self, backends: list[str]):
        self.backends = [b.rstrip("/") for b in backends]
        self.healthy = {b: False for b in self.backends}   # unknown until the first health check
        self.served = {b: 0 for b in self.backends}
        self._next = itertools.cycle(range(len(self.backends)))
        self.client = httpx.AsyncClient(timeout=httpx.Timeout(60.0, connect=2.0))

    def order(self) -> list[str]:
        """All servers, starting with the next one in turn."""
        start = next(self._next)
        return self.backends[start:] + self.backends[:start]

    async def check_health(self) -> None:
        async def one(b: str) -> None:
            try:
                r = await self.client.get(b + "/health", timeout=2.0)
                self.healthy[b] = r.status_code == 200
            except httpx.HTTPError:
                self.healthy[b] = False
        await asyncio.gather(*(one(b) for b in self.backends))

    async def health_loop(self) -> None:
        while True:
            await self.check_health()
            await asyncio.sleep(HEALTH_INTERVAL)

    async def forward(self, request: Request) -> Response:
        body = await request.body()
        headers = [(k, v) for k, v in request.headers.items() if k.lower() not in HOP_BY_HOP]
        client_ip = request.client.host if request.client else ""
        previous = request.headers.get("x-forwarded-for")
        headers = [(k, v) for k, v in headers if k.lower() != "x-forwarded-for"]
        headers.append(("x-forwarded-for", f"{previous}, {client_ip}" if previous else client_ip))
        path = request.url.path + (f"?{request.url.query}" if request.url.query else "")

        candidates = [b for b in self.order() if self.healthy[b]] or self.order()  # none known healthy: try all
        for backend in candidates:
            try:
                r = await self.client.request(request.method, backend + path, headers=headers, content=body)
            except (httpx.ConnectError, httpx.ConnectTimeout):
                self.healthy[backend] = False           # never reached the server: safe to try the next
                continue
            except httpx.HTTPError as e:
                self.healthy[backend] = False
                return JSONResponse({"detail": f"server failed during the request ({type(e).__name__})"},
                                    status_code=502)
            self.served[backend] += 1
            out = [(k, v) for k, v in r.headers.multi_items() if k.lower() not in HOP_BY_HOP]
            response = Response(r.content, status_code=r.status_code)
            response.raw_headers = [(k.encode("latin-1"), v.encode("latin-1")) for k, v in out] + [
                (b"content-length", str(len(r.content)).encode())]
            return response
        return JSONResponse({"detail": "no app server is available"}, status_code=503)

    async def status(self, request: Request) -> JSONResponse:
        return JSONResponse({"backends": [{"url": b, "healthy": self.healthy[b], "requests_served": self.served[b]}
                                          for b in self.backends]})


def create_app(backends: list[str]) -> Starlette:
    balancer = Balancer(backends)

    @asynccontextmanager
    async def lifespan(app):
        await balancer.check_health()
        task = asyncio.create_task(balancer.health_loop())
        yield
        task.cancel()
        await balancer.client.aclose()

    methods = ["GET", "POST", "PUT", "PATCH", "DELETE", "OPTIONS", "HEAD"]
    app = Starlette(routes=[Route("/balancer/status", balancer.status),
                            Route("/{path:path}", balancer.forward, methods=methods)], lifespan=lifespan)
    app.state.balancer = balancer
    return app


def serve(app, port: int) -> None:
    """Listen on IPv4 and IPv6 (see run.py: makes http://localhost fast on Windows)."""
    if socket.has_dualstack_ipv6():
        sock = socket.create_server(("::", port), family=socket.AF_INET6, dualstack_ipv6=True)
    else:
        sock = socket.create_server(("0.0.0.0", port))
    uvicorn.Server(uvicorn.Config(app, log_level="warning")).run(sockets=[sock])


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--port", type=int, default=8000)
    p.add_argument("--backend", action="append", required=True, help="an app server URL; repeat for each")
    a = p.parse_args()
    print(f"Load balancer on http://localhost:{a.port} -> {', '.join(a.backend)}")
    serve(create_app(a.backend), a.port)


if __name__ == "__main__":
    main()

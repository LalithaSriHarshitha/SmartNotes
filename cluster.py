"""Run several app servers behind the load balancer (Version 4).

    python cluster.py                    # 2 app servers + balancer -> http://localhost:8000
    python cluster.py --instances 3
    python cluster.py --database-url postgresql://user@host:5432/db

What it starts:
- the project's PostgreSQL (postgres_local.py), unless --database-url is given;
- N app servers (run.py) on ports 8001, 8002, ..., all using the same database,
  named server-1, server-2, ... (every response says which one answered, in the
  X-Served-By header);
- the load balancer (balancer.py) on port 8000, which shares requests between them.

Open http://localhost:8000 and use the app as usual. http://localhost:8000/balancer/status
shows each server's health and how many requests it answered. Stop everything
with Ctrl + C. On several real machines the picture is the same: the servers run
on different machines and point to one database server.

Each app server loads its own copy of the classifier and the embedding model
(about 10 s and a few hundred MB of memory each).
"""
from __future__ import annotations

import argparse
import os
import subprocess
import sys
import time
from pathlib import Path

import httpx

import postgres_local
from balancer import create_app, serve

ROOT = Path(__file__).resolve().parent


def wait_until_up(urls: list[str], timeout: float = 180) -> None:
    deadline = time.time() + timeout
    pending = set(urls)
    while pending and time.time() < deadline:
        for u in list(pending):
            try:
                if httpx.get(u + "/health", timeout=2).status_code == 200:
                    pending.discard(u)
                    print(f"  {u} is up")
            except httpx.HTTPError:
                pass
        time.sleep(1)
    if pending:
        print(f"  not up after {timeout:.0f} s: {', '.join(sorted(pending))} (the balancer will skip them)")


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--instances", type=int, default=2)
    p.add_argument("--port", type=int, default=8000)
    p.add_argument("--database-url", help="PostgreSQL URL; default: the project's own (postgres_local.py)")
    a = p.parse_args()

    url = a.database_url
    if not url:
        postgres_local.start()
        url = postgres_local.URL

    servers, urls = [], []
    for i in range(a.instances):
        port = a.port + 1 + i
        env = {**os.environ, "SMART_NOTES_DATABASE_URL": url, "SMART_NOTES_INSTANCE": f"server-{i + 1}",
               "SMART_NOTES_TRUST_PROXY": "1"}
        servers.append(subprocess.Popen([sys.executable, str(ROOT / "run.py"), "--port", str(port)], env=env, cwd=ROOT))
        urls.append(f"http://127.0.0.1:{port}")
    try:
        print(f"Starting {a.instances} app servers (about 10 s each, in parallel) ...")
        wait_until_up(urls)
        print(f"\nSmart Notes cluster: open http://localhost:{a.port}   "
              f"(status: http://localhost:{a.port}/balancer/status)\n")
        serve(create_app(urls), a.port)
    finally:
        for s in servers:
            s.terminate()
        for s in servers:
            try:
                s.wait(timeout=10)
            except subprocess.TimeoutExpired:
                s.kill()
        print("Stopped the app servers.")


if __name__ == "__main__":
    main()

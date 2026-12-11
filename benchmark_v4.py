"""Version 4 measurements: several app servers, one PostgreSQL, one load balancer.

    python benchmark_v4.py

Starts its own PostgreSQL database (smartnotes_bench, emptied first), two app
servers (ports 8101, 8102) and the load balancer (port 8100), then measures:
1. load sharing: which server answered 40 requests
2. a login made through one server works on every server (shared sessions)
3. 100 notes added by 20 parallel clients: all saved, all IDs different
4. login rate limiting holds across servers
5. failover: one server is killed while clients keep adding notes
6. many writer processes at once: SQLite vs PostgreSQL (no servers, storage only)
Everything it starts is stopped at the end. Your real notes are not touched.
"""
from __future__ import annotations

import os
import subprocess
import sys
import tempfile
import time
from collections import Counter
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

import httpx

import postgres_local

ROOT = Path(__file__).resolve().parent
BENCH_DB = "smartnotes_bench"
BENCH_URL = f"postgresql://{postgres_local.USER}@127.0.0.1:{postgres_local.PORT}/{BENCH_DB}"
LB = "http://127.0.0.1:8100"
SERVERS = {"server-1": "http://127.0.0.1:8101", "server-2": "http://127.0.0.1:8102"}
PASSWORD = "Bench-pass1!"


def fresh_database() -> None:
    import psycopg
    postgres_local.start(quiet=True)
    admin = f"postgresql://{postgres_local.USER}@127.0.0.1:{postgres_local.PORT}/postgres"
    with psycopg.connect(admin, autocommit=True) as con:
        con.execute(f"DROP DATABASE IF EXISTS {BENCH_DB} WITH (FORCE)")
        con.execute(f"CREATE DATABASE {BENCH_DB}")


def wait_up(url: str, timeout: float = 180) -> None:
    deadline = time.time() + timeout
    while time.time() < deadline:
        try:
            if httpx.get(url + "/health", timeout=2).status_code == 200:
                return
        except httpx.HTTPError:
            pass
        time.sleep(0.5)
    raise RuntimeError(f"{url} did not start")


def start_servers() -> dict[str, subprocess.Popen]:
    procs = {}
    for name, url in SERVERS.items():
        env = {**os.environ, "SMART_NOTES_DATABASE_URL": BENCH_URL, "SMART_NOTES_INSTANCE": name,
               "SMART_NOTES_TRUST_PROXY": "1"}
        procs[name] = subprocess.Popen([sys.executable, "run.py", "--port", url.rsplit(":", 1)[1]], env=env, cwd=ROOT,
                                       stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    args = [sys.executable, "balancer.py", "--port", "8100"] + sum((["--backend", u] for u in SERVERS.values()), [])
    procs["balancer"] = subprocess.Popen(args, cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for url in list(SERVERS.values()) + [LB]:
        wait_up(url)
    time.sleep(2.5)  # let the balancer's health check see both servers
    return procs


def auth_headers(client: httpx.Client, username: str) -> dict:
    client.post(f"{LB}/api/register", json={"username": username, "password": PASSWORD})
    r = client.post(f"{LB}/api/login", json={"username": username, "password": PASSWORD})
    r.raise_for_status()
    return {"Authorization": f"Bearer {r.json()['token']}"}


def cluster_measurements() -> None:
    with httpx.Client(timeout=30) as c:
        h = auth_headers(c, "bench")

        # 1. load sharing
        served = Counter(c.get(f"{LB}/api/notes", headers=h).headers["X-Served-By"] for _ in range(40))
        print(f"1. 40 requests through the balancer were answered by: {dict(sorted(served.items()))}")

        # 2. shared sessions
        ok = {name: c.get(f"{url}/api/me", headers=h).status_code for name, url in SERVERS.items()}
        print(f"2. one login token, used directly on each server: {ok}  (200 = accepted)")

        # 3. parallel writes. The clients share one connection pool, as a browser
        # keeps its connections open. (A new httpx.Client per request costs about
        # 0.1 s of CPU on the client side and made this look 7x slower.)
        def add(i):
            r = c.post(f"{LB}/api/notes", json={"text": f"Buy item number {i}"}, headers=h)
            return r.status_code, r.json().get("id"), r.headers.get("X-Served-By")
        t = time.perf_counter()
        with ThreadPoolExecutor(20) as pool:
            results = list(pool.map(add, range(100)))
        secs = time.perf_counter() - t
        ids = [i for s, i, _ in results if s == 201]
        print(f"3. 100 notes from 20 parallel clients: {len(ids)} saved, {len(set(ids))} different IDs, "
              f"{secs:.1f} s; served by {dict(sorted(Counter(w for *_, w in results).items()))}")


def failover(procs: dict[str, subprocess.Popen]) -> None:
    with httpx.Client(timeout=30) as c:
        h = auth_headers(c, "bench")
        statuses, killed_at = [], None
        for i in range(60):
            if i == 20:
                procs["server-1"].kill()
                killed_at = time.perf_counter()
            r = c.post(f"{LB}/api/notes", json={"text": f"Failover note {i}"}, headers=h)
            statuses.append((r.status_code, r.headers.get("X-Served-By")))
        before, after = statuses[:20], statuses[20:]
        failed = [s for s, _ in after if s != 201]
        print(f"5. 60 notes added one after another; server-1 killed after note 20:")
        print(f"   before: {Counter(w for _, w in before)}; after: {Counter(w for _, w in after)}")
        print(f"   failed requests after the kill: {len(failed)} of 40 {Counter(failed) if failed else ''}")
        status = c.get(f"{LB}/balancer/status").json()["backends"]
        print(f"   balancer status: {[(b['url'][-4:], b['healthy']) for b in status]}")


def rate_limit() -> None:
    with httpx.Client(timeout=30) as c:
        c.post(f"{LB}/api/register", json={"username": "victim", "password": PASSWORD})
        codes = []
        for _ in range(6):
            r = c.post(f"{LB}/api/login", json={"username": "victim", "password": "Wrong-pass1!"})
            codes.append((r.status_code, r.headers.get("X-Served-By")))
        print(f"4. 6 wrong passwords through the balancer: {codes}")


WRITER = """
import sys, time
sys.path.insert(0, sys.argv[1])
from smart_notes.db import open_database
from smart_notes.store import NoteStore
from smart_notes.classifier import NoteClassifier
store, model = NoteStore(open_database()), NoteClassifier.load()
start = time.perf_counter()
for i in range(int(sys.argv[3])):
    store.add(1, f"Pay bill {sys.argv[2]}-{i}", model)
print(f"{start:.6f} {time.perf_counter():.6f}")   # when this writer's loop started and ended
"""


def writers(kind: str, n_proc: int = 8, per_proc: int = 50) -> None:
    from smart_notes.auth import UserStore
    from smart_notes.db import Database, PostgresDatabase
    from smart_notes.store import NoteStore
    env = dict(os.environ)
    env.pop("SMART_NOTES_DATABASE_URL", None)
    if kind == "SQLite":
        path = Path(tempfile.mkdtemp()) / "bench.db"
        env["SMART_NOTES_DB"] = str(path)
        db = Database(path)
    else:
        fresh_database()
        env["SMART_NOTES_DATABASE_URL"] = BENCH_URL
        db = PostgresDatabase(BENCH_URL)
    UserStore(db).register("writer", PASSWORD)
    procs = [subprocess.Popen([sys.executable, "-c", WRITER, str(ROOT), str(i), str(per_proc)], env=env,
                              stdout=subprocess.PIPE, text=True) for i in range(n_proc)]
    outs = [p.communicate()[0].split() for p in procs]
    codes = [p.returncode for p in procs]
    # From the first writer starting its loop to the last one finishing (process start-up excluded).
    secs = max(float(o[1]) for o in outs) - min(float(o[0]) for o in outs)
    notes = NoteStore(db).list(1)
    if hasattr(db, "close"):
        db.close()
    total = n_proc * per_proc
    print(f"   {kind:10}: {len(notes)} of {total} saved, {len({n['id'] for n in notes})} different IDs, "
          f"exit codes {sorted(set(codes))}, writing took {secs:.2f} s ({total / secs:.0f} notes/s)")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    fresh_database()
    print("Starting PostgreSQL, 2 app servers and the load balancer (about 20 s) ...\n")
    procs = start_servers()
    try:
        cluster_measurements()
        rate_limit()
        failover(procs)
    finally:
        for p in procs.values():
            p.kill()
        for p in procs.values():
            p.wait()
    print("\n6. Many writer processes at once (8 processes x 50 notes, storage only, no servers):")
    writers("SQLite")
    writers("PostgreSQL")


if __name__ == "__main__":
    main()

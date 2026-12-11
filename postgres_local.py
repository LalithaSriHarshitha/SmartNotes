"""A private PostgreSQL server for this project (Version 4).

    python postgres_local.py start     # first time: creates storage/pgdata, then starts
    python postgres_local.py status
    python postgres_local.py stop
    python postgres_local.py url       # prints the connection URL

It uses the PostgreSQL programs already installed on the computer (found on the
PATH, or under C:/Program Files/PostgreSQL/<version>/bin), but runs its own
database cluster in storage/pgdata on port 5433. Any other PostgreSQL on the
computer is left alone.

Security: the cluster accepts connections only from this computer (127.0.0.1 /
::1), without a password ("trust"). That is fine for local development and the
interview demo; a real deployment would use passwords or certificates.
"""
from __future__ import annotations

import argparse
import glob
import os
import shutil
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent
DATA = ROOT / "storage" / "pgdata"
LOG = ROOT / "storage" / "postgres.log"
PORT = 5433
DB_NAME = "smartnotes"
TEST_DB_NAME = "smartnotes_test"   # for pytest: its tables are dropped before every test
USER = "smartnotes"
URL = f"postgresql://{USER}@127.0.0.1:{PORT}/{DB_NAME}"
TEST_URL = f"postgresql://{USER}@127.0.0.1:{PORT}/{TEST_DB_NAME}"


def bin_dir() -> Path:
    found = shutil.which("pg_ctl")
    if found:
        return Path(found).parent
    candidates = sorted(glob.glob("C:/Program Files/PostgreSQL/*/bin/pg_ctl.exe"), reverse=True)
    if candidates:
        return Path(candidates[0]).parent
    sys.exit("PostgreSQL programs (pg_ctl, initdb) not found. Install PostgreSQL or add its bin folder to PATH.")


def run(program: str, *args: str, check: bool = True) -> subprocess.CompletedProcess:
    exe = bin_dir() / (program + (".exe" if os.name == "nt" else ""))
    return subprocess.run([str(exe), *args], capture_output=True, text=True, check=check)


def running() -> bool:
    return DATA.exists() and run("pg_ctl", "status", "-D", str(DATA), check=False).returncode == 0


def init() -> None:
    print(f"Creating a new database cluster in {DATA} ...")
    DATA.parent.mkdir(parents=True, exist_ok=True)
    run("initdb", "-D", str(DATA), "-U", USER, "--auth=trust", "--encoding=UTF8", "--no-locale")
    conf = DATA / "postgresql.conf"
    with conf.open("a", encoding="utf-8") as f:
        f.write(f"\n# Smart Notes (postgres_local.py)\nport = {PORT}\nlisten_addresses = 'localhost'\n"
                "max_connections = 100\n")


def start(quiet: bool = False) -> None:
    say = (lambda *a: None) if quiet else print
    if not DATA.exists():
        init()
    if running():
        say(f"Already running on port {PORT}.")
    else:
        # No output capture: on Windows the server inherits pg_ctl's pipes, and
        # waiting for them to close would wait until the server stops.
        exe = bin_dir() / ("pg_ctl.exe" if os.name == "nt" else "pg_ctl")
        subprocess.run([str(exe), "start", "-D", str(DATA), "-l", str(LOG), "-w"], check=True,
                       stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        say(f"Started PostgreSQL on port {PORT} (log: {LOG}).")
    for name in (DB_NAME, TEST_DB_NAME):
        exists = run("psql", "-h", "127.0.0.1", "-p", str(PORT), "-U", USER, "-d", "postgres", "-tAc",
                     f"SELECT 1 FROM pg_database WHERE datname = '{name}'").stdout.strip()
        if exists != "1":
            run("createdb", "-h", "127.0.0.1", "-p", str(PORT), "-U", USER, name)
            say(f"Created database {name}.")
    say(f"App database:  {URL}")
    say(f"Test database: {TEST_URL}")


def stop() -> None:
    if running():
        run("pg_ctl", "stop", "-D", str(DATA), "-m", "fast", "-w")
        print("Stopped.")
    else:
        print("Not running.")


def main() -> None:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("command", choices=["start", "stop", "status", "url"])
    a = p.parse_args()
    if a.command == "start":
        start()
    elif a.command == "stop":
        stop()
    elif a.command == "status":
        print(f"running on port {PORT}" if running() else "not running")
    else:
        print(URL)


if __name__ == "__main__":
    main()

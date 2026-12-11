"""Copy everything from the SQLite database to PostgreSQL (Version 4).

    python migrate_sqlite_to_postgres.py                    # storage/notes.db -> the project's PostgreSQL
    python migrate_sqlite_to_postgres.py --sqlite other.db --database-url postgresql://...

Copies users (same IDs, so every note keeps its owner), login sessions (so
nobody has to log in again) and notes (with their embeddings and
corrections). Failed-login records are not copied. No data in the SQLite file
is changed (an older file gets Version 4's new, empty columns added first,
exactly as the app itself would do).

It refuses to run if the PostgreSQL database already has users, so it can
never mix two sets of accounts.
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

import postgres_local
from smart_notes.db import DEFAULT_DB, Database, PostgresDatabase

USER_COLS = ["id", "username", "password_hash", "display_name", "next_note_id", "created_at"]
NOTE_COLS = ["user_id", "id", "text", "category", "uncertain", "confidence", "source", "created_at",
             "embedding", "corrected", "predicted_category"]


def copy(source: Database, target: PostgresDatabase) -> dict:
    with target.connect() as con:
        if con.execute("SELECT COUNT(*) FROM users").fetchone()[0]:
            raise SystemExit("The PostgreSQL database already has users; not copying into it.")
    with source.connect() as src:
        users = [dict(r) for r in src.execute(f"SELECT {', '.join(USER_COLS)} FROM users")]
        sessions = [dict(r) for r in src.execute("SELECT token_hash, user_id, expires_at FROM sessions")]
        notes = [dict(r) for r in src.execute(f"SELECT {', '.join(NOTE_COLS)} FROM notes")]
    with target.transaction() as con:
        for u in users:
            # OVERRIDING SYSTEM VALUE: keep the same user IDs instead of new ones
            con.execute(f"INSERT INTO users ({', '.join(USER_COLS)}) OVERRIDING SYSTEM VALUE "
                        f"VALUES ({', '.join(':' + c for c in USER_COLS)})", u)
        if users:
            # the next new account must get an ID after the copied ones
            con.execute("SELECT setval(pg_get_serial_sequence('users', 'id'), (SELECT MAX(id) FROM users))")
        for s in sessions:
            con.execute("INSERT INTO sessions (token_hash, user_id, expires_at) VALUES (:token_hash, :user_id, :expires_at)", s)
        for n in notes:
            con.execute(f"INSERT INTO notes ({', '.join(NOTE_COLS)}) VALUES ({', '.join(':' + c for c in NOTE_COLS)})", n)
    return {"users": len(users), "sessions": len(sessions), "notes": len(notes)}


def main() -> None:
    p = argparse.ArgumentParser()
    p.add_argument("--sqlite", type=Path, default=DEFAULT_DB)
    p.add_argument("--database-url", help="default: the project's own PostgreSQL (postgres_local.py)")
    a = p.parse_args()
    if not a.sqlite.exists():
        sys.exit(f"No SQLite database at {a.sqlite}")
    url = a.database_url
    if not url:
        postgres_local.start(quiet=True)
        url = postgres_local.URL
    target = PostgresDatabase(url)
    try:
        counts = copy(Database(a.sqlite), target)
    finally:
        target.close()
    print(f"Copied {counts['users']} users, {counts['sessions']} sessions and {counts['notes']} notes "
          f"from {a.sqlite} to {target.describe()}.")


if __name__ == "__main__":
    main()

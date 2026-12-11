"""The database: SQLite (default) or PostgreSQL (Version 4).

    SQLite      one file, storage/notes.db, created automatically. Nothing to
                install. Good for one machine (Versions 2 and 3).
    PostgreSQL  set SMART_NOTES_DATABASE_URL=postgresql://... (Version 4). A
                database server that several app servers, on one or many
                machines, can share. `python postgres_local.py start` runs one.

Both classes offer the same two methods, so the rest of the code does not care
which one it gets:
    connect()      a connection for reading
    transaction()  a connection whose changes all happen, or none do
SQL is written once with `?` / `:name` placeholders and only standard features
that both databases support (RETURNING, ON CONFLICT DO NOTHING); the
PostgreSQL connection translates the placeholders.

Why SQLite in Version 2 (instead of the Version 1 JSON file): several processes
can write at the same time without losing data (benchmark_v2.py). Why
PostgreSQL in Version 4: SQLite is a file on one machine and lets one process
write at a time; PostgreSQL is a server that many app servers on many machines
connect to, with row-level locks so writers rarely wait for each other.
"""
from __future__ import annotations

import os
import re
import sqlite3
from contextlib import contextmanager
from pathlib import Path

from .classifier import ROOT

DEFAULT_DB = ROOT / "storage" / "notes.db"

SQLITE_SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT NOT NULL,
    display_name  TEXT NOT NULL DEFAULT '',          -- optional name shown in the profile
    next_note_id  INTEGER NOT NULL DEFAULT 1,       -- counter for U0001, U0002, ...
    created_at    TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,                    -- sha256 of the login token, never the token itself
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    expires_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS notes (
    user_id    INTEGER NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    id         TEXT NOT NULL,                       -- N001-N012 or U0001...; unique per user
    text       TEXT NOT NULL,
    category   TEXT NOT NULL,                       -- shown category (the user's correction, if any)
    uncertain  INTEGER NOT NULL,                    -- 0/1 (SQLite has no boolean type)
    confidence REAL NOT NULL,
    source     TEXT NOT NULL,                       -- 'starter' | 'user' | 'imported'
    created_at TEXT NOT NULL,
    embedding  BLOB,                                -- Version 3: 384 float32 values (NULL until computed)
    corrected  INTEGER NOT NULL DEFAULT 0,          -- Version 4: 1 if the user changed the category
    predicted_category TEXT,                        -- Version 4: the model's original category, if corrected
    PRIMARY KEY (user_id, id)
);

CREATE INDEX IF NOT EXISTS notes_by_category ON notes (user_id, category);

CREATE TABLE IF NOT EXISTS login_attempts (         -- Version 4: failed logins, for rate limiting
    key          TEXT NOT NULL,                     -- lower(username) + '|' + client IP
    attempted_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS login_attempts_by_key ON login_attempts (key, attempted_at);
"""

# The same tables in PostgreSQL's dialect.
POSTGRES_SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id            BIGINT GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    username      TEXT NOT NULL,
    password_hash TEXT NOT NULL,
    display_name  TEXT NOT NULL DEFAULT '',
    next_note_id  INTEGER NOT NULL DEFAULT 1,
    created_at    TEXT NOT NULL
);
CREATE UNIQUE INDEX IF NOT EXISTS users_username_ci ON users (lower(username));

CREATE TABLE IF NOT EXISTS sessions (
    token_hash TEXT PRIMARY KEY,
    user_id    BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    expires_at TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS notes (
    user_id    BIGINT NOT NULL REFERENCES users(id) ON DELETE CASCADE,
    id         TEXT NOT NULL,
    text       TEXT NOT NULL,
    category   TEXT NOT NULL,
    uncertain  INTEGER NOT NULL,
    confidence DOUBLE PRECISION NOT NULL,
    source     TEXT NOT NULL,
    created_at TEXT NOT NULL,
    embedding  BYTEA,
    corrected  INTEGER NOT NULL DEFAULT 0,
    predicted_category TEXT,
    PRIMARY KEY (user_id, id)
);
CREATE INDEX IF NOT EXISTS notes_by_category ON notes (user_id, category);

CREATE TABLE IF NOT EXISTS login_attempts (
    key          TEXT NOT NULL,
    attempted_at TEXT NOT NULL
);
CREATE INDEX IF NOT EXISTS login_attempts_by_key ON login_attempts (key, attempted_at);
"""


class Database:
    """SQLite. Each operation opens its own short-lived connection, so this is
    safe to use from several threads and processes."""
    dialect = "sqlite"
    integrity_errors: tuple = (sqlite3.IntegrityError,)

    def __init__(self, path: Path = DEFAULT_DB):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as con:
            # WAL lets readers keep reading while one writer writes.
            con.execute("PRAGMA journal_mode=WAL")
            con.executescript(SQLITE_SCHEMA)
            # Older databases get the columns added since they were created.
            self._add_missing(con, "users", {"display_name": "TEXT NOT NULL DEFAULT ''"})
            self._add_missing(con, "notes", {"embedding": "BLOB",                 # Version 3: filled in on search
                                             "corrected": "INTEGER NOT NULL DEFAULT 0",
                                             "predicted_category": "TEXT"})

    @staticmethod
    def _add_missing(con, table: str, columns: dict[str, str]) -> None:
        have = {r["name"] for r in con.execute(f"PRAGMA table_info({table})")}
        for name, definition in columns.items():
            if name not in have:
                con.execute(f"ALTER TABLE {table} ADD COLUMN {name} {definition}")

    @contextmanager
    def connect(self):
        # timeout: wait up to 10 s for another writer instead of failing at once
        con = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        con.row_factory = sqlite3.Row
        con.execute("PRAGMA foreign_keys=ON")
        try:
            yield con
        finally:
            con.close()

    @contextmanager
    def transaction(self):
        """BEGIN IMMEDIATE takes the write lock at the start, so two processes
        cannot both read the same ID counter and hand out the same ID."""
        with self.connect() as con:
            con.execute("BEGIN IMMEDIATE")
            try:
                yield con
                con.execute("COMMIT")
            except BaseException:
                con.execute("ROLLBACK")
                raise

    def describe(self) -> str:
        return f"SQLite {self.path}"


# ------------------------------------------------------------------ PostgreSQL
_NAMED = re.compile(r"(?<![:\w]):([A-Za-z_]\w*)")


def _to_postgres(sql: str) -> str:
    """`?` -> `%s` and `:name` -> `%(name)s` (psycopg's placeholders)."""
    return _NAMED.sub(r"%(\1)s", sql.replace("%", "%%").replace("?", "%s"))


class _Row(dict):
    """A row usable like sqlite3.Row: row["column"], row[0] and dict(row)."""
    def __init__(self, columns, values):
        super().__init__(zip(columns, values))
        self._values = values

    def __getitem__(self, key):
        return self._values[key] if isinstance(key, int) else super().__getitem__(key)


def _row_factory(cursor):
    columns = [c.name for c in cursor.description] if cursor.description else []
    return lambda values: _Row(columns, values)


class _PostgresConnection:
    def __init__(self, con):
        self._con = con

    def execute(self, sql: str, params=()):
        cur = self._con.cursor(row_factory=_row_factory)
        cur.execute(_to_postgres(sql), params)
        return cur


class PostgresDatabase:
    """PostgreSQL through a connection pool: connections are opened once and
    reused, instead of costing a new login on every request."""
    dialect = "postgres"

    def __init__(self, url: str, min_size: int = 1, max_size: int = 10):
        import psycopg
        from psycopg_pool import ConnectionPool
        self.url = url
        self.integrity_errors = (psycopg.errors.IntegrityError,)
        self.pool = ConnectionPool(url, min_size=min_size, max_size=max_size, open=True,
                                   kwargs={"autocommit": False})
        self.pool.wait(timeout=10)
        with self.pool.connection() as con:
            # Several app servers may start at the same moment; an advisory lock
            # makes them create the tables one after another.
            con.execute("SELECT pg_advisory_xact_lock(4242)")
            con.execute(POSTGRES_SCHEMA)

    @contextmanager
    def connect(self):
        # The pool commits when the block ends and rolls back on an error.
        with self.pool.connection() as con:
            yield _PostgresConnection(con)

    @contextmanager
    def transaction(self):
        with self.pool.connection() as con:
            with con.transaction():
                yield _PostgresConnection(con)

    def close(self) -> None:
        self.pool.close()

    def describe(self) -> str:
        return "PostgreSQL " + re.sub(r"//[^@/]*@", "//", self.url)  # never print a password


def open_database(path: Path | None = None):
    """PostgreSQL if SMART_NOTES_DATABASE_URL is set, otherwise SQLite
    (SMART_NOTES_DB, or storage/notes.db)."""
    url = os.environ.get("SMART_NOTES_DATABASE_URL")
    if url:
        return PostgresDatabase(url)
    return Database(Path(path or os.environ.get("SMART_NOTES_DB", DEFAULT_DB)))

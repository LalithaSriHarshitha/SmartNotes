"""SQLite database: one file (storage/notes.db), created automatically.

Why SQLite in Version 2 (instead of the Version 1 JSON file):
- Several processes can write at the same time without losing data. With the
  JSON file, two processes (e.g. the server and load_starter.py, or two server
  workers) could both read the file, each add a note, and the second write would
  erase the first (benchmark_v2.py demonstrates this).
- Each change is a transaction: it either fully happens or not at all.
- Only the rows needed are read, not the whole file.

Each operation opens its own short-lived connection, so this is safe to use
from several threads and processes.
"""
from __future__ import annotations

import sqlite3
from contextlib import contextmanager
from pathlib import Path

from .classifier import ROOT

DEFAULT_DB = ROOT / "storage" / "notes.db"

SCHEMA = """
CREATE TABLE IF NOT EXISTS users (
    id            INTEGER PRIMARY KEY AUTOINCREMENT,
    username      TEXT NOT NULL UNIQUE COLLATE NOCASE,
    password_hash TEXT NOT NULL,
    display_name  TEXT NOT NULL DEFAULT '',          -- optional name shown in the profile
    next_note_id  INTEGER NOT NULL DEFAULT 1,      -- counter for U0001, U0002, ...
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
    category   TEXT NOT NULL,
    uncertain  INTEGER NOT NULL,                    -- 0/1 (SQLite has no boolean type)
    confidence REAL NOT NULL,
    source     TEXT NOT NULL,                       -- 'starter' | 'user' | 'imported'
    created_at TEXT NOT NULL,
    embedding  BLOB,                                -- Version 3: 384 float32 values for semantic search
                                                    -- (NULL until computed)
    PRIMARY KEY (user_id, id)
);

CREATE INDEX IF NOT EXISTS notes_by_category ON notes (user_id, category);
"""


class Database:
    def __init__(self, path: Path = DEFAULT_DB):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as con:
            # WAL lets readers keep reading while one writer writes.
            con.execute("PRAGMA journal_mode=WAL")
            con.executescript(SCHEMA)
            # Databases created before display_name existed get the new column.
            columns = {r["name"] for r in con.execute("PRAGMA table_info(users)")}
            if "display_name" not in columns:
                con.execute("ALTER TABLE users ADD COLUMN display_name TEXT NOT NULL DEFAULT ''")
            # Version 2 databases get the embedding column; their notes are
            # embedded the first time their owner searches (NoteStore.search_data).
            if "embedding" not in {r["name"] for r in con.execute("PRAGMA table_info(notes)")}:
                con.execute("ALTER TABLE notes ADD COLUMN embedding BLOB")

    @contextmanager
    def connect(self):
        """A connection that commits on success and rolls back on any error."""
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

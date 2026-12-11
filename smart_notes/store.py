"""Note storage in SQLite (Version 2). Every operation is for one user.

- Each user has their own notes; one user can never read, search or delete
  another user's notes (every query has `WHERE user_id = ?`).
- Each user's own notes get IDs U0001, U0002, ... from a counter stored in
  the users table, so IDs never collide with the starter IDs N001-N012 and are
  never reused after a delete.
- Each user can load the 12 starter notes into their account; loading twice
  adds nothing.
"""
from __future__ import annotations

from datetime import datetime, timezone

from .classifier import NoteClassifier
from .data import load_starter_notes
from .db import Database


def make_note(note_id: str, text: str, model: NoteClassifier, source: str) -> dict:
    """Classify a note and build its record (also used by evaluate_search.py)."""
    p = model.predict(text)
    return {"id": note_id, "text": text, "category": p.category, "uncertain": p.uncertain,
            "confidence": p.confidence, "source": source,
            "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}


def _row_to_note(row) -> dict:
    d = dict(row)
    d.pop("user_id", None)
    d["uncertain"] = bool(d["uncertain"])
    return d


_INSERT = ("INSERT INTO notes (user_id, id, text, category, uncertain, confidence, source, created_at) "
           "VALUES (:user_id, :id, :text, :category, :uncertain, :confidence, :source, :created_at)")
_COLUMNS = "id, text, category, uncertain, confidence, source, created_at"


class NoteStore:
    def __init__(self, db: Database):
        self.db = db

    def list(self, user_id: int, category: str | None = None) -> list[dict]:
        sql, args = f"SELECT {_COLUMNS} FROM notes WHERE user_id = ?", [user_id]
        if category == "Uncertain":
            sql += " AND uncertain = 1"
        elif category:
            sql += " AND category = ?"
            args.append(category)
        sql += " ORDER BY created_at, id"
        with self.db.connect() as con:
            return [_row_to_note(r) for r in con.execute(sql, args)]

    def get(self, user_id: int, note_id: str) -> dict | None:
        with self.db.connect() as con:
            row = con.execute(f"SELECT {_COLUMNS} FROM notes WHERE user_id = ? AND id = ?",
                              (user_id, note_id)).fetchone()
        return _row_to_note(row) if row else None

    def add(self, user_id: int, text: str, model: NoteClassifier, source: str = "user") -> dict:
        text = text.strip()
        if not text:
            raise ValueError("Note text is empty.")
        prediction = make_note("", text, model, source)  # classify before taking the write lock
        with self.db.transaction() as con:
            n = con.execute("SELECT next_note_id FROM users WHERE id = ?", (user_id,)).fetchone()[0]
            con.execute("UPDATE users SET next_note_id = next_note_id + 1 WHERE id = ?", (user_id,))
            note = {**prediction, "id": f"U{n:04d}"}
            con.execute(_INSERT, {**note, "user_id": user_id, "uncertain": int(note["uncertain"])})
        return note

    def load_starter(self, user_id: int, model: NoteClassifier) -> int:
        notes = [make_note(s["id"], s["text"], model, "starter") for s in load_starter_notes()]
        with self.db.transaction() as con:
            before = con.total_changes
            for note in notes:
                # INSERT OR IGNORE: skip IDs this user already has -> no duplicates
                con.execute(_INSERT.replace("INSERT", "INSERT OR IGNORE", 1),
                            {**note, "user_id": user_id, "uncertain": int(note["uncertain"])})
            return con.total_changes - before

    def delete(self, user_id: int, note_id: str) -> bool:
        with self.db.transaction() as con:
            return con.execute("DELETE FROM notes WHERE user_id = ? AND id = ?", (user_id, note_id)).rowcount > 0

    def count(self, user_id: int) -> int:
        with self.db.connect() as con:
            return con.execute("SELECT COUNT(*) FROM notes WHERE user_id = ?", (user_id,)).fetchone()[0]

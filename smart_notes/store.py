"""Note storage in SQLite (Version 2). Every operation is for one user.

- Each user has their own notes; one user can never read, search or delete
  another user's notes (every query has `WHERE user_id = ?`).
- Each user's own notes get IDs U0001, U0002, ... from a counter stored in
  the users table, so IDs never collide with the starter IDs N001-N012 and are
  never reused after a delete.
- Each user can load the 12 starter notes into their account; loading twice
  adds nothing.
- Version 3: each note also stores its embedding (for semantic search),
  computed once when the note is saved. Notes saved without one (Version 2
  databases, or tools run without the embedding model) get it computed the
  first time their owner searches.
- Version 4: a user can correct a note's category. The correction is shown
  from then on, the model's original guess is kept, and retrain.py can learn
  from all corrections. Works with SQLite and PostgreSQL (see db.py).
"""
from __future__ import annotations

from datetime import datetime, timezone

import numpy as np

from .classifier import NoteClassifier
from .data import load_starter_notes
from .db import Database
from .embeddings import from_blob, to_blob


def make_note(note_id: str, text: str, model: NoteClassifier, source: str) -> dict:
    """Classify a note and build its record (also used by evaluate_search.py)."""
    p = model.predict(text)
    return {"id": note_id, "text": text, "category": p.category, "uncertain": p.uncertain,
            "confidence": p.confidence, "source": source,
            "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "corrected": False}


def _row_to_note(row) -> dict:
    d = dict(row)
    d.pop("user_id", None)
    d["uncertain"] = bool(d["uncertain"])
    d["corrected"] = bool(d["corrected"])
    return d


_INSERT = ("INSERT INTO notes (user_id, id, text, category, uncertain, confidence, source, created_at, embedding) "
           "VALUES (:user_id, :id, :text, :category, :uncertain, :confidence, :source, :created_at, :embedding)")
_COLUMNS = "id, text, category, uncertain, confidence, source, created_at, corrected"
_ADD_IF_NEW = " ON CONFLICT (user_id, id) DO NOTHING"  # SQLite and PostgreSQL both understand this


class NoteStore:
    def __init__(self, db: Database, embedder=None):
        self.db = db
        self.embedder = embedder  # None: notes are saved without embeddings

    def _embed(self, texts: list[str]) -> list[bytes | None]:
        if self.embedder is None:
            return [None] * len(texts)
        return [to_blob(v) for v in self.embedder.encode(texts)]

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
        # classify and embed before taking the write lock, so writers wait less
        prediction = make_note("", text, model, source)
        embedding = self._embed([text])[0]
        with self.db.transaction() as con:
            # One statement both reads and advances the counter. It locks the
            # user's row (PostgreSQL) or the database (SQLite) until commit,
            # so two servers can never hand out the same ID.
            n = con.execute("UPDATE users SET next_note_id = next_note_id + 1 WHERE id = ? "
                            "RETURNING next_note_id - 1", (user_id,)).fetchone()[0]
            note = {**prediction, "id": f"U{n:04d}"}
            con.execute(_INSERT, {**note, "user_id": user_id, "uncertain": int(note["uncertain"]),
                                  "embedding": embedding})
        return note

    def load_starter(self, user_id: int, model: NoteClassifier) -> int:
        notes = [make_note(s["id"], s["text"], model, "starter") for s in load_starter_notes()]
        embeddings = self._embed([n["text"] for n in notes])
        added = 0
        with self.db.transaction() as con:
            for note, embedding in zip(notes, embeddings):
                # ON CONFLICT DO NOTHING: skip IDs this user already has -> no duplicates
                added += con.execute(_INSERT + _ADD_IF_NEW,
                                     {**note, "user_id": user_id, "uncertain": int(note["uncertain"]),
                                      "embedding": embedding}).rowcount
        return added

    def search_data(self, user_id: int) -> tuple[list[dict], np.ndarray]:
        """The user's notes and their embeddings (one row per note, same order).
        Missing embeddings are computed now and saved, so this happens once."""
        if self.embedder is None:
            raise RuntimeError("search_data needs the embedding model")
        with self.db.connect() as con:
            rows = con.execute(f"SELECT {_COLUMNS}, embedding FROM notes WHERE user_id = ? "
                               "ORDER BY created_at, id", (user_id,)).fetchall()
        notes = [_row_to_note(r) for r in rows]
        for n in notes:
            n.pop("embedding")
        missing = [i for i, r in enumerate(rows) if r["embedding"] is None]
        vectors = [None if r["embedding"] is None else from_blob(r["embedding"]) for r in rows]
        if missing:
            blobs = self._embed([notes[i]["text"] for i in missing])
            with self.db.transaction() as con:
                for i, blob in zip(missing, blobs):
                    con.execute("UPDATE notes SET embedding = ? WHERE user_id = ? AND id = ?",
                                (blob, user_id, notes[i]["id"]))
                    vectors[i] = from_blob(blob)
        matrix = np.vstack(vectors) if vectors else np.zeros((0, 384), dtype=np.float32)
        return notes, matrix

    def correct(self, user_id: int, note_id: str, category: str) -> dict | None:
        """Set the note's category to the user's choice. The first correction
        keeps the model's original guess in predicted_category. A corrected
        note is no longer Uncertain: a person has decided."""
        with self.db.transaction() as con:
            changed = con.execute(
                "UPDATE notes SET predicted_category = COALESCE(predicted_category, category), "
                "category = ?, uncertain = 0, corrected = 1 WHERE user_id = ? AND id = ?",
                (category, user_id, note_id)).rowcount
        return self.get(user_id, note_id) if changed else None

    def edit(self, user_id: int, note_id: str, text: str, model: NoteClassifier) -> dict | None:
        """Replace a note's text. The note keeps its ID, source and created_at;
        everything that came from the old text is recomputed: category,
        uncertain flag, confidence and the search embedding (otherwise semantic
        search would still match the old words). A category correction was a
        judgement about the old text, so it is dropped: the note is shown with
        the model's new guess, and retrain.py will not pair the new text with
        a label the user chose for different words."""
        text = text.strip()
        if not text:
            raise ValueError("Note text is empty.")
        prediction = make_note(note_id, text, model, "")  # classify and embed outside the write lock
        embedding = self._embed([text])[0]
        with self.db.transaction() as con:
            changed = con.execute(
                "UPDATE notes SET text = ?, category = ?, uncertain = ?, confidence = ?, embedding = ?, "
                "corrected = 0, predicted_category = NULL WHERE user_id = ? AND id = ?",
                (text, prediction["category"], int(prediction["uncertain"]), prediction["confidence"],
                 embedding, user_id, note_id)).rowcount
        return self.get(user_id, note_id) if changed else None

    def corrections(self) -> list[dict]:
        """Every user's corrections, for retrain.py: text, the user's category
        and what the model had predicted."""
        with self.db.connect() as con:
            return [dict(r) for r in con.execute(
                "SELECT text, category, predicted_category FROM notes WHERE corrected = 1 ORDER BY created_at")]

    def delete(self, user_id: int, note_id: str) -> bool:
        with self.db.transaction() as con:
            return con.execute("DELETE FROM notes WHERE user_id = ? AND id = ?", (user_id, note_id)).rowcount > 0

    def count(self, user_id: int) -> int:
        with self.db.connect() as con:
            return con.execute("SELECT COUNT(*) FROM notes WHERE user_id = ?", (user_id,)).fetchone()[0]

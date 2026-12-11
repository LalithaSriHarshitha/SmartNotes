"""VERSION 1 note storage in a single JSON file (kept for migration and comparison).

Version 2 uses smart_notes/store.py (SQLite). This file is used only by
migrate_json.py and benchmark_v2.py.

- User notes get IDs U0001, U0002, ... so they can never collide with the
  starter IDs N001-N012.
- The file is re-read on every operation, so the web server and the
  `load_starter.py` command always see the same notes.
- Writes go to a temporary file that then replaces the real one, so a crash
  mid-write cannot leave a half-written notes file.
"""
from __future__ import annotations

import json
import os
import threading
from datetime import datetime, timezone
from pathlib import Path

from .classifier import ROOT, NoteClassifier
from .data import load_starter_notes

DEFAULT_STORE = ROOT / "storage" / "notes.json"


class JsonNoteStore:
    def __init__(self, path: Path = DEFAULT_STORE):
        self.path = Path(path)
        self._lock = threading.Lock()

    # --- file I/O ---
    def _read(self) -> dict:
        if not self.path.exists():
            return {"next_user_id": 1, "notes": []}
        return json.loads(self.path.read_text(encoding="utf-8"))

    def _write(self, state: dict) -> None:
        self.path.parent.mkdir(parents=True, exist_ok=True)
        tmp = self.path.with_suffix(".tmp")
        tmp.write_text(json.dumps(state, indent=2, ensure_ascii=False), encoding="utf-8")
        os.replace(tmp, self.path)

    # --- public API ---
    def list(self, category: str | None = None) -> list[dict]:
        notes = self._read()["notes"]
        if category == "Uncertain":
            return [n for n in notes if n["uncertain"]]
        if category:
            return [n for n in notes if n["category"] == category]
        return notes

    def get(self, note_id: str) -> dict | None:
        return next((n for n in self._read()["notes"] if n["id"] == note_id), None)

    def add(self, text: str, model: NoteClassifier) -> dict:
        text = text.strip()
        if not text:
            raise ValueError("Note text is empty.")
        with self._lock:
            state = self._read()
            note = self._make_note(f"U{state['next_user_id']:04d}", text, model, "user")
            state["next_user_id"] += 1
            state["notes"].append(note)
            self._write(state)
        return note

    def load_starter(self, model: NoteClassifier) -> int:
        """Add the starter notes with their original IDs. Already-present IDs
        are skipped, so running this twice creates no duplicates."""
        with self._lock:
            state = self._read()
            existing = {n["id"] for n in state["notes"]}
            added = [self._make_note(s["id"], s["text"], model, "starter")
                     for s in load_starter_notes() if s["id"] not in existing]
            state["notes"].extend(added)
            self._write(state)
        return len(added)

    def delete(self, note_id: str) -> bool:
        with self._lock:
            state = self._read()
            before = len(state["notes"])
            state["notes"] = [n for n in state["notes"] if n["id"] != note_id]
            self._write(state)
            return len(state["notes"]) < before

    @staticmethod
    def _make_note(note_id: str, text: str, model: NoteClassifier, source: str) -> dict:
        p = model.predict(text)
        return {"id": note_id, "text": text, "category": p.category, "uncertain": p.uncertain,
                "confidence": p.confidence, "source": source,
                "created_at": datetime.now(timezone.utc).isoformat(timespec="seconds")}

"""Move Version 1 notes (storage/notes.json) into a Version 2 user account.

    python migrate_json.py --user alice
    python migrate_json.py --user alice --file path/to/notes.json

- Keeps each note's ID, text, category, uncertain flag and date.
- Notes whose ID the user already has are skipped, so running it twice is safe.
- Sets the user's U-number counter past the highest imported U-ID, so new
  notes never reuse an imported ID.
- The JSON file is only read, never changed or deleted.
"""
import argparse
import os
import sys
from pathlib import Path

from smart_notes.auth import UserStore
from smart_notes.db import DEFAULT_DB, Database
from smart_notes.json_store import DEFAULT_STORE, JsonNoteStore


def migrate(db: Database, user_id: int, json_path: Path) -> int:
    notes = JsonNoteStore(json_path).list()
    with db.transaction() as con:
        before = con.total_changes
        for n in notes:
            con.execute(
                "INSERT OR IGNORE INTO notes (user_id, id, text, category, uncertain, confidence, source, created_at) "
                "VALUES (?, ?, ?, ?, ?, ?, ?, ?)",
                (user_id, n["id"], n["text"], n["category"], int(n["uncertain"]), n["confidence"],
                 n.get("source", "imported"), n["created_at"]))
        added = con.total_changes - before
        highest = max((int(n["id"][1:]) for n in notes if n["id"].startswith("U")), default=0)
        con.execute("UPDATE users SET next_note_id = MAX(next_note_id, ?) WHERE id = ?", (highest + 1, user_id))
    return added


if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--user", required=True)
    p.add_argument("--file", type=Path, default=DEFAULT_STORE)
    a = p.parse_args()
    if not a.file.exists():
        sys.exit(f"No Version 1 notes file at {a.file}")
    db = Database(Path(os.environ.get("SMART_NOTES_DB", DEFAULT_DB)))
    user = UserStore(db).get_by_username(a.user)
    if user is None:
        sys.exit(f"No user {a.user!r}. Register in the web app first.")
    print(f"Imported {migrate(db, user['id'], a.file)} notes from {a.file} into {user['username']}'s account.")

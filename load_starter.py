"""Load data/starter_notes.json (IDs N001-N012) into one user's notes.

    python load_starter.py --user alice

The user must exist (register in the web app first). Safe to run more than
once: notes whose ID the user already has are skipped. Works whether or not the
server is running (SQLite handles both writing at once).
"""
import argparse
import os
import sys
from pathlib import Path

from smart_notes.auth import UserStore
from smart_notes.classifier import NoteClassifier
from smart_notes.db import DEFAULT_DB, Database
from smart_notes.store import NoteStore

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("--user", required=True, help="username to load the sample notes for")
    username = p.parse_args().user
    db = Database(Path(os.environ.get("SMART_NOTES_DB", DEFAULT_DB)))
    user = UserStore(db).get_by_username(username)
    if user is None:
        sys.exit(f"No user {username!r}. Register in the web app first.")
    store = NoteStore(db)
    added = store.load_starter(user["id"], NoteClassifier.load())
    print(f"Added {added} starter notes for {user['username']} ({store.count(user['id'])} notes in total).")

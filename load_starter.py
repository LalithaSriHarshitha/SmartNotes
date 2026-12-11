"""Load data/starter_notes.json (IDs N001-N012) into the notes file.

    python load_starter.py

Safe to run more than once: notes whose ID already exists are skipped.
Works whether or not the server is running (both use storage/notes.json).
"""
import os
from pathlib import Path

from smart_notes.classifier import NoteClassifier
from smart_notes.store import DEFAULT_STORE, NoteStore

if __name__ == "__main__":
    store = NoteStore(Path(os.environ.get("SMART_NOTES_STORE", DEFAULT_STORE)))
    added = store.load_starter(NoteClassifier.load())
    print(f"Added {added} starter notes ({len(store.list())} notes in {store.path}).")

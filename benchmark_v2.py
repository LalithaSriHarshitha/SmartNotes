"""Measurements behind the Version 2 changes.

    python benchmark_v2.py

1. Two processes each add 100 notes at the same time:
   Version 1 JSON file vs Version 2 SQLite. Counts notes lost.
2. Hybrid search time for one user with 12 / 100 / 500 / 1000 notes,
   with and without the cached search index.

Uses temporary files only; your real notes are not touched.
"""
from __future__ import annotations

import statistics
import subprocess
import sys
import tempfile
import time
from pathlib import Path

ROOT = Path(__file__).resolve().parent
N_PER_PROCESS = 100

JSON_WRITER = """
import sys; sys.path.insert(0, sys.argv[1])
from pathlib import Path
from smart_notes.json_store import JsonNoteStore
from smart_notes.classifier import NoteClassifier
store, model = JsonNoteStore(Path(sys.argv[2])), NoteClassifier.load()
for i in range(int(sys.argv[4])):
    store.add(f"Pay bill {sys.argv[3]}-{i}", model)
"""

SQLITE_WRITER = """
import sys; sys.path.insert(0, sys.argv[1])
from pathlib import Path
from smart_notes.db import Database
from smart_notes.store import NoteStore
from smart_notes.classifier import NoteClassifier
store, model = NoteStore(Database(Path(sys.argv[2]))), NoteClassifier.load()
for i in range(int(sys.argv[4])):
    store.add(1, f"Pay bill {sys.argv[3]}-{i}", model)
"""


def run_writers(script: str, path: Path) -> tuple[float, list[int]]:
    start = time.perf_counter()
    procs = [subprocess.Popen([sys.executable, "-c", script, str(ROOT), str(path), name, str(N_PER_PROCESS)],
                              stderr=subprocess.PIPE, text=True) for name in "AB"]
    codes = []
    for p in procs:
        _, err = p.communicate(timeout=300)
        codes.append(p.returncode)
        if p.returncode:
            print("   writer error:", err.strip().splitlines()[-1])
    return time.perf_counter() - start, codes


def concurrency_test(tmp: Path) -> None:
    from smart_notes.auth import UserStore
    from smart_notes.db import Database
    from smart_notes.json_store import JsonNoteStore
    from smart_notes.store import NoteStore

    expected = 2 * N_PER_PROCESS
    print(f"1. Two processes each add {N_PER_PROCESS} notes at the same time (expected total: {expected})")

    json_path = tmp / "notes.json"
    secs, codes = run_writers(JSON_WRITER, json_path)
    try:
        saved = len(JsonNoteStore(json_path).list())
    except Exception as e:  # the file itself can be left corrupted
        saved = f"unreadable ({type(e).__name__})"
    print(f"   Version 1 JSON  : {saved} notes saved, writer exit codes {codes}, {secs:.1f} s")

    db_path = tmp / "notes.db"
    UserStore(Database(db_path)).register("bench", "password123")
    secs, codes = run_writers(SQLITE_WRITER, db_path)
    notes = NoteStore(Database(db_path)).list(1)
    print(f"   Version 2 SQLite: {len(notes)} notes saved, {len({n['id'] for n in notes})} unique IDs, "
          f"writer exit codes {codes}, {secs:.1f} s")


def search_speed() -> None:
    from smart_notes.classifier import NoteClassifier
    from smart_notes.data import load_train
    from smart_notes.search import _index, search
    from smart_notes.store import make_note

    model = NoteClassifier.load()
    texts = load_train()["text"].tolist()
    queries = ["hotel", "what do I need to buy?", "money transfer", "exam on Friday", "feed the dog"]
    print("\n2. Hybrid search time for one user (median over 5 queries)")
    print("   first search after the notes changed (index rebuilt) | repeat search (cached index)")
    for n in (12, 100, 500, 1000):
        notes = [make_note(f"U{i:04d}", f"{texts[i % len(texts)]} #{i}", model, "user") for i in range(n)]
        cold, warm = [], []
        for q in queries:
            _index.cache_clear()
            t = time.perf_counter(); search(q, notes, model); cold.append(time.perf_counter() - t)
            t = time.perf_counter(); search(q, notes, model); warm.append(time.perf_counter() - t)
        print(f"   {n:5d} notes: {1000 * statistics.median(cold):6.1f} ms | {1000 * statistics.median(warm):6.1f} ms")


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    with tempfile.TemporaryDirectory() as d:
        concurrency_test(Path(d))
    search_speed()


if __name__ == "__main__":
    main()

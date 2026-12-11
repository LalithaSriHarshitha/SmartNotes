"""Version 2: many writers at once lose nothing; Version 1 notes can be imported."""
import json
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path

from smart_notes.auth import UserStore
from smart_notes.classifier import NoteClassifier
from smart_notes.db import Database
from smart_notes.store import NoteStore

ROOT = Path(__file__).resolve().parent.parent


def test_parallel_threads_get_unique_ids_and_lose_nothing(db_path):
    db = Database(db_path)
    uid = UserStore(db).register("alice", "password123")["id"]
    store, model = NoteStore(db), NoteClassifier.load()
    with ThreadPoolExecutor(max_workers=8) as pool:
        ids = list(pool.map(lambda i: store.add(uid, f"Buy item number {i}", model)["id"], range(80)))
    assert len(set(ids)) == 80
    assert store.count(uid) == 80


WRITER = """
import sys
sys.path.insert(0, sys.argv[1])
from pathlib import Path
from smart_notes.db import Database
from smart_notes.store import NoteStore
from smart_notes.classifier import NoteClassifier
store, model = NoteStore(Database(Path(sys.argv[2]))), NoteClassifier.load()
for i in range(25):
    store.add(1, f"Pay bill {sys.argv[3]}-{i}", model)
"""


def test_parallel_processes_lose_nothing(db_path):
    """Two separate processes (like two server workers) writing at the same time."""
    UserStore(Database(db_path)).register("alice", "password123")
    procs = [subprocess.Popen([sys.executable, "-c", WRITER, str(ROOT), str(db_path), name]) for name in "AB"]
    assert all(p.wait(timeout=60) == 0 for p in procs)
    notes = NoteStore(Database(db_path)).list(1)
    assert len(notes) == 50
    assert len({n["id"] for n in notes}) == 50


def test_migrate_v1_json_keeps_ids_and_advances_counter(db_path, tmp_path):
    from migrate_json import migrate
    v1 = {"next_user_id": 4, "notes": [
        {"id": "N001", "text": "My Python test is on Friday at 10 AM.", "category": "Study", "uncertain": False,
         "confidence": 0.94, "source": "starter", "created_at": "2026-12-11T09:00:00+00:00"},
        {"id": "U0003", "text": "Call grandma this weekend", "category": "Money", "uncertain": True,
         "confidence": 0.28, "source": "user", "created_at": "2026-12-11T09:05:00+00:00"}]}
    path = tmp_path / "notes.json"
    path.write_text(json.dumps(v1), encoding="utf-8")
    db = Database(db_path)
    uid = UserStore(db).register("alice", "password123")["id"]

    assert migrate(db, uid, path) == 2
    assert migrate(db, uid, path) == 0  # running twice adds nothing
    store = NoteStore(db)
    assert store.get(uid, "U0003")["uncertain"] is True
    assert store.add(uid, "Buy shoes", NoteClassifier.load())["id"] == "U0004"  # never reuses U0003

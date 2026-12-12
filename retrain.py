"""Retrain the classifier with users' corrections (Version 4).

    python retrain.py                         # corrections from the app's database
    python retrain.py --extra data/demo_corrections.csv   # plus corrections from a CSV (text,category)
    python retrain.py --dry-run               # report only, never replace the model

When a user changes a note's category in the app, the note is stored with
corrected = 1. This script:
1. collects all corrections (a text corrected differently by different users
   gets the majority category; ties are skipped);
2. drops corrections that are copies or near-copies (same sentence template)
   of a validation note, so validation stays a fair test;
3. trains the current model variant on train.csv + corrections;
4. compares the new model with the current one on validation;
5. replaces models/classifier.joblib only if macro-F1 is not lower ("deploy
   only if not worse"). The previous model is kept as
   models/classifier.previous.joblib, and reports/retrain.json records the run.

Servers load the model when they start, so restart them after a deployment.

Privacy: this trains one shared model on all users' corrected notes. A real
product would need the users' consent for that, or per-user models.
"""
from __future__ import annotations

import argparse
import json
import shutil
import sys
from collections import Counter, defaultdict
from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
from sklearn.metrics import accuracy_score, f1_score

from smart_notes.classifier import LABELS, MODEL_PATH, ROOT, NoteClassifier, build_pipeline
from smart_notes.data import load_train, load_validation, template_key

PREVIOUS_PATH = MODEL_PATH.with_name("classifier.previous.joblib")
REPORT_PATH = ROOT / "reports" / "retrain.json"


def _key(text: str) -> str:
    return " ".join(text.lower().split())


def clean_corrections(rows: list[dict]) -> tuple[list[dict], dict]:
    """Majority category per text; drop validation copies and near-copies."""
    validation = load_validation()
    val_texts = {_key(t) for t in validation["text"]}
    val_templates = {template_key(t) for t in validation["text"]}
    votes: dict[str, Counter] = defaultdict(Counter)
    original: dict[str, str] = {}
    for r in rows:
        if r["category"] in LABELS and str(r["text"]).strip():
            votes[_key(r["text"])][r["category"]] += 1
            original.setdefault(_key(r["text"]), str(r["text"]).strip())
    kept, stats = [], Counter()
    for key, counter in votes.items():
        (best, n), *rest = counter.most_common()
        text = original[key]
        if rest and rest[0][1] == n:
            stats["skipped_tie"] += 1
        elif key in val_texts or template_key(text) in val_templates:
            stats["skipped_validation_overlap"] += 1
        else:
            kept.append({"text": text, "category": best})
    stats["used"] = len(kept)
    return kept, dict(stats)


def evaluate(model: NoteClassifier, validation: pd.DataFrame) -> dict:
    pred = model.pipeline.predict(validation["text"].tolist())
    return {"accuracy": round(accuracy_score(validation["category"], pred), 4),
            "macro_f1": round(f1_score(validation["category"], pred, average="macro"), 4)}


def retrain(rows: list[dict], save: bool = True, model_path: Path = MODEL_PATH) -> dict:
    current = NoteClassifier.load(model_path, allow_fallback=False)  # never retrain the fallback in its place
    if current.variant == "embeddings":
        from smart_notes.embeddings import try_load
        if try_load() is None:
            raise SystemExit("Retraining the embedding classifier needs the sentence-embedding model "
                             "(sentence-transformers installed, SMART_NOTES_SEARCH not set to hybrid).")
    corrections, stats = clean_corrections(rows)
    report = {"time": datetime.now(timezone.utc).isoformat(timespec="seconds"),
              "corrections_received": len(rows), **stats, "variant": current.variant}
    validation = load_validation()
    report["current"] = evaluate(current, validation)
    if not corrections:
        report.update(decision="nothing to learn: no usable corrections", deployed=False)
        return report

    train = load_train()
    texts = train["text"].tolist() + [c["text"] for c in corrections]
    labels = train["category"].tolist() + [c["category"] for c in corrections]
    candidate = NoteClassifier(build_pipeline(current.variant).fit(texts, labels), current.threshold, current.variant)
    report["candidate"] = evaluate(candidate, validation)
    learned = candidate.pipeline.predict([c["text"] for c in corrections])
    report["candidate_agrees_with_corrections"] = round(
        sum(p == c["category"] for p, c in zip(learned, corrections)) / len(corrections), 4)

    better_or_equal = report["candidate"]["macro_f1"] >= report["current"]["macro_f1"]
    report["deployed"] = bool(save and better_or_equal)
    if not better_or_equal:
        report["decision"] = "kept the current model: the candidate is worse on validation"
    elif not save:
        report["decision"] = "dry run: the candidate would be deployed"
    else:
        shutil.copy2(model_path, model_path.with_name(PREVIOUS_PATH.name))
        candidate.save(model_path)
        report["decision"] = "deployed: the candidate is not worse on validation (restart the servers)"
    return report


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    ap = argparse.ArgumentParser()
    ap.add_argument("--extra", type=Path, help="CSV with text,category columns, added to the database's corrections")
    ap.add_argument("--no-database", action="store_true", help="use only --extra, not the app's database")
    ap.add_argument("--dry-run", action="store_true", help="never replace the model")
    a = ap.parse_args()

    rows: list[dict] = []
    if not a.no_database:
        from smart_notes.db import open_database
        from smart_notes.store import NoteStore
        db = open_database()
        rows += NoteStore(db).corrections()
        print(f"{len(rows)} correction(s) in {db.describe()}")
    if a.extra:
        extra = pd.read_csv(a.extra).to_dict("records")
        print(f"{len(extra)} correction(s) from {a.extra}")
        rows += extra

    report = retrain(rows, save=not a.dry_run)
    print(json.dumps(report, indent=2))
    REPORT_PATH.parent.mkdir(exist_ok=True)
    REPORT_PATH.write_text(json.dumps(report, indent=2), encoding="utf-8")


if __name__ == "__main__":
    main()

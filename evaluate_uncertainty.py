"""Trade-off of the `uncertain` flag at several thresholds.

    python evaluate_uncertainty.py

A note is uncertain when the model's highest class probability is below the
threshold. For each threshold we report the share of out-of-scope notes that
are flagged (want high) and the share of validation notes that are flagged
(want low), plus how many of the model's wrong validation predictions get
flagged. The out-of-scope notes are NOT used for training.
"""
from __future__ import annotations

import sys

import numpy as np

from smart_notes.classifier import LABELS, NoteClassifier
from smart_notes.data import load_out_of_scope, load_validation

THRESHOLDS = [0.35, 0.40, 0.45, 0.50, 0.55, 0.60, 0.70]


def main() -> None:
    sys.stdout.reconfigure(encoding="utf-8")
    model = NoteClassifier.load()
    val = load_validation()
    oos = load_out_of_scope()

    p_val = model.predict_proba(val["text"].tolist())
    p_oos = model.predict_proba(oos)
    conf_val, conf_oos = p_val.max(1), p_oos.max(1)
    wrong = np.array([LABELS[i] for i in p_val.argmax(1)]) != val["category"].to_numpy()

    print(f"model threshold in use: {model.threshold}")
    print(f"{'threshold':>9} | {'out-of-scope flagged':>20} | {'validation flagged':>18} | {'wrong val preds flagged':>23}")
    for t in THRESHOLDS:
        mark = "  <- chosen" if abs(t - model.threshold) < 1e-9 else ""
        print(f"{t:9.2f} | {np.mean(conf_oos < t):>5.0%} ({sum(conf_oos < t):2d}/{len(oos)})        "
              f"| {np.mean(conf_val < t):>5.0%} ({sum(conf_val < t):2d}/{len(val)})     "
              f"| {sum((conf_val < t) & wrong)}/{wrong.sum()}{mark}")

    print("\nOut-of-scope notes at the chosen threshold:")
    for text, probs in zip(oos, p_oos):
        c = probs.max()
        status = "flagged  " if c < model.threshold else "MISSED   "
        print(f"  {status} {c:.2f} {LABELS[probs.argmax()]:9} {text}")


if __name__ == "__main__":
    main()

"""Experiment: classify notes with sentence-embedding vectors instead of (or as
well as) TF-IDF. Same protocol as train.py:

  1. choose between models with template-grouped 5-fold CV on train.csv only
  2. evaluate the chosen model once on validation.csv
  3. check the Uncertain flag (threshold 0.50) on out_of_scope_examples.csv

Does not change models/classifier.joblib.   python experiment_embeddings.py
"""
from __future__ import annotations

import sys

import numpy as np
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import accuracy_score, confusion_matrix, f1_score
from sklearn.model_selection import GroupKFold, cross_val_score
from sklearn.pipeline import FeatureUnion, Pipeline

from smart_notes.classifier import DEFAULT_THRESHOLD, LABELS, SEED, build_pipeline
from smart_notes.data import load_out_of_scope, load_train, load_validation, template_key
from smart_notes.embeddings import Embedder

sys.stdout.reconfigure(encoding="utf-8")

train, val, oos = load_train(), load_validation(), load_out_of_scope()
Xtr, ytr = train["text"].tolist(), train["category"].tolist()
Xva, yva = val["text"].tolist(), val["category"].tolist()
groups = [template_key(t) for t in Xtr]

print("Encoding all notes with all-MiniLM-L6-v2 ...")
embedder = Embedder()
all_texts = list(dict.fromkeys(Xtr + Xva + oos))
VECTORS = dict(zip(all_texts, embedder.encode(all_texts)))


class Embed(BaseEstimator, TransformerMixin):
    """Text -> its 384-number sentence vector (precomputed above)."""
    def fit(self, X, y=None):
        self.fitted_ = True  # stateless, but scikit-learn checks for a fitted attribute
        return self

    def transform(self, X):
        return np.vstack([VECTORS[t] for t in X])


class Scaled(BaseEstimator, TransformerMixin):
    """Multiply the embedding block so it is not drowned out by the TF-IDF block."""
    def __init__(self, weight: float = 1.0):
        self.weight = weight

    def fit(self, X, y=None):
        self.fitted_ = True
        return self

    def transform(self, X):
        return X * self.weight


def lr(C):
    return LogisticRegression(C=C, max_iter=5000, random_state=SEED)


def emb_only(C):
    return Pipeline([("emb", Embed()), ("clf", lr(C))])


def tfidf_plus_emb(C, weight):
    tfidf_features = build_pipeline("word+char-stop").steps[0][1]  # the current feature union
    feats = FeatureUnion([("tfidf", tfidf_features),
                          ("emb", Pipeline([("e", Embed()), ("w", Scaled(weight))]))])
    return Pipeline([("features", feats), ("clf", lr(C))])


candidates = {"current: TF-IDF word+char-stop (C=10)": lambda: build_pipeline("word+char-stop")}
for C in (1, 10, 100):
    candidates[f"embeddings only (C={C})"] = lambda C=C: emb_only(C)
for C in (10,):
    for w in (1, 2, 4):
        candidates[f"TF-IDF + embeddings x{w} (C={C})"] = lambda C=C, w=w: tfidf_plus_emb(C, w)

print("\n== Model selection: template-grouped 5-fold CV on train.csv (macro-F1) ==")
cv = {}
for name, make in candidates.items():
    s = cross_val_score(make(), Xtr, ytr, groups=groups, cv=GroupKFold(5), scoring="f1_macro",
                        error_score="raise")
    cv[name] = s.mean()
    print(f"  {name:42} {s.mean():.3f} (+/- {s.std():.3f})")
chosen = max(cv, key=cv.get)
print(f"  -> chosen by CV: {chosen}")

print("\n== Validation (50 new notes) and out-of-scope (12 notes) ==")
print(f"  {'model':42} {'acc':>5} {'mF1':>6} {'val flagged':>12} {'wrong flagged':>14} {'OOS flagged':>12}")
results = {}
for name in ["current: TF-IDF word+char-stop (C=10)", chosen]:
    m = candidates[name]().fit(Xtr, ytr)
    p = m.predict_proba(Xva)
    pred = m.classes_[p.argmax(1)]
    conf = p.max(1)
    flagged = conf < DEFAULT_THRESHOLD
    wrong = pred != np.array(yva)
    oos_flagged = (m.predict_proba(oos).max(1) < DEFAULT_THRESHOLD).sum()
    results[name] = (m, pred)
    print(f"  {name:42} {accuracy_score(yva, pred):5.3f} {f1_score(yva, pred, average='macro'):6.3f} "
          f"{flagged.sum():>8}/50 {(flagged & wrong).sum():>9}/{wrong.sum():<4} {oos_flagged:>9}/12")

m, pred = results[chosen]
print(f"\nConfusion matrix for {chosen} (rows = true, columns = predicted): {LABELS}")
for label, row in zip(LABELS, confusion_matrix(yva, pred, labels=LABELS)):
    print(f"  {label:9} {row}")
print("\nMistakes:")
for t, y, p in zip(Xva, yva, pred):
    if y != p:
        print(f"  {t!r}: true {y}, predicted {p}")

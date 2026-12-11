"""Note search. Three approaches, compared in evaluate_search.py:

keyword  Baseline. Score = share of the query's content words that appear in
         the note (stop words like "my", "the", "what" are ignored).
tfidf    Cosine similarity of TF-IDF vectors (words + character 3-5 grams, so
         "flights" still matches "flight"). Fitted on the notes being searched.
hybrid   tfidf + a category bonus from the trained classifier: when the
         classifier is confident about the query's category, notes in that
         category get a bonus. This lets "money transfer" find "Move ₹2,000
         into the savings account" although they share no words.  (used by the app)

Every approach returns only results above a minimum score, so an unrelated
query returns nothing instead of a list of unrelated notes.
"""
from __future__ import annotations

import re
from functools import lru_cache

import numpy as np
from sklearn.feature_extraction.text import ENGLISH_STOP_WORDS, TfidfVectorizer
from sklearn.metrics.pairwise import cosine_similarity
from sklearn.pipeline import FeatureUnion

from .classifier import NoteClassifier, normalize

APPROACHES = ["keyword", "tfidf", "hybrid"]
# Results must score above this. 0.20 for the TF-IDF scores: below it, matches
# were mostly shared word endings ("ment" in "appointment" / "assignment").
# Chosen by inspecting the scores of the queries in data/ (small set; see RESULTS.md).
MIN_SCORE = {"keyword": 0.0, "tfidf": 0.20, "hybrid": 0.20, "category": 0.20}
CATEGORY_BONUS = 0.25  # weight of the classifier's query-category probability


def content_words(text: str) -> list[str]:
    words = re.findall(r"[a-z0-9]+", normalize(text))
    return [w for w in words if w not in ENGLISH_STOP_WORDS]


def _stem(w: str) -> str:
    return w[:-1] if len(w) > 3 and w.endswith("s") else w


def keyword_scores(query: str, notes: list[dict]) -> np.ndarray:
    q = {_stem(w) for w in content_words(query)}
    if not q:
        return np.zeros(len(notes))
    return np.array([len(q & {_stem(w) for w in content_words(n["text"])}) / len(q) for n in notes])


@lru_cache(maxsize=256)
def _index(texts: tuple[str, ...]):
    """Fit the TF-IDF search index for one set of notes and keep it (Version 2).

    The key is the exact tuple of note texts, so the cache can never return an
    out-of-date index: adding, editing or deleting a note changes the key and
    the index is rebuilt. Repeat searches over unchanged notes skip the refit.
    Up to 256 indexes (roughly: active users) are kept per server process.
    """
    vec = FeatureUnion([
        ("word", TfidfVectorizer(sublinear_tf=True)),
        ("char", TfidfVectorizer(analyzer="char_wb", ngram_range=(3, 5), sublinear_tf=True)),
    ])
    X = vec.fit_transform([" ".join(content_words(t)) for t in texts])
    return vec, X


def tfidf_scores(query: str, notes: list[dict]) -> np.ndarray:
    q = " ".join(content_words(query))
    if not q:
        return np.zeros(len(notes))
    vec, X = _index(tuple(n["text"] for n in notes))
    return cosine_similarity(vec.transform([q]), X)[0]  # in [0, 1]


def hybrid_scores(query: str, notes: list[dict], model: NoteClassifier) -> np.ndarray:
    scores = tfidf_scores(query, notes)
    pred = model.predict(query)
    if not pred.uncertain:
        bonus = np.array([pred.probabilities[n["category"]] for n in notes])
        scores = scores + CATEGORY_BONUS * bonus
    return scores


def category_scores(query: str, notes: list[dict], model: NoteClassifier) -> np.ndarray:
    """Control used only in evaluate_search.py: the category bonus on its own,
    to show how much of the hybrid score comes from the category alone."""
    pred = model.predict(query)
    if pred.uncertain:
        return np.zeros(len(notes))
    return np.array([pred.probabilities[n["category"]] for n in notes])


def search(query: str, notes: list[dict], model: NoteClassifier | None = None,
           approach: str = "hybrid", top_k: int = 5) -> list[dict]:
    """Return up to top_k notes (best first) with a `score`, above MIN_SCORE."""
    if not notes or not query.strip():
        return []
    if approach == "keyword":
        scores = keyword_scores(query, notes)
    elif approach == "tfidf":
        scores = tfidf_scores(query, notes)
    elif approach == "hybrid":
        if model is None:
            raise ValueError("hybrid search needs the classifier")
        scores = hybrid_scores(query, notes, model)
    elif approach == "category":
        scores = category_scores(query, notes, model)
    else:
        raise ValueError(f"unknown approach {approach!r}")
    order = sorted(range(len(notes)), key=lambda i: (-scores[i], notes[i]["id"]))
    return [{**notes[i], "score": round(float(scores[i]), 3)}
            for i in order[:top_k] if scores[i] > MIN_SCORE[approach]]

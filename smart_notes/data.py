"""Loading the supplied datasets, the baselines, and template grouping for CV."""
from __future__ import annotations

import json
import re
from collections import Counter

import pandas as pd

from .classifier import LABELS, ROOT, normalize

DATA = ROOT / "data"


def load_train() -> pd.DataFrame:
    return pd.read_csv(DATA / "train.csv")


def load_validation() -> pd.DataFrame:
    return pd.read_csv(DATA / "validation.csv")


def load_hard_notes() -> pd.DataFrame:
    """24 extra notes written to be tricky (words that point to the wrong category).
    Never used for training or for choosing a model: only to find mistakes."""
    return pd.read_csv(DATA / "hard_notes.csv")


def load_out_of_scope() -> list[str]:
    return pd.read_csv(DATA / "out_of_scope_examples.csv")["text"].tolist()


def load_starter_notes() -> list[dict]:
    return json.loads((DATA / "starter_notes.json").read_text(encoding="utf-8"))


# --- Template grouping -------------------------------------------------------
# train.csv is built from ~48 sentence templates, each filled with different
# subjects / cities / items / days ("Book a hotel in Chennai for Sunday",
# "Book a hotel in Mumbai for Saturday"). Ordinary k-fold CV puts near-copies
# of the same sentence in both the train and test folds, which made CV report
# ~0.96 while validation (whose templates never appear in train) was ~0.66.
# Grouping by template makes CV measure generalisation to new wording.
_SLOTS = (r"python|biology|chemistry|economics|history|mathematics|statistics|machine learning|"
          r"bengaluru|chennai|mumbai|delhi|kochi|pune|jaipur|"
          r"backpack|laptop stand|water bottle|headphones|keyboard|desk lamp|notebook|a birthday gift")
_DAYS = r"monday|tuesday|wednesday|thursday|friday|saturday|sunday|tonight|tomorrow|today|datetoken"


def template_key(text: str) -> str:
    """Reduce a note to its sentence template by blanking the slot words."""
    t = normalize(text)
    t = re.sub(rf"\b({_SLOTS})\b", " slot ", t)
    t = re.sub(rf"\b({_DAYS})\b", " day ", t)
    t = re.sub(r"\b(this|on|the|by|for|a)\b", " ", t)
    t = re.sub(r"[^a-z ]", " ", t)
    return re.sub(r"\s+", " ", t).strip()


# --- Baselines ---------------------------------------------------------------
class MajorityBaseline:
    """Always predicts the most frequent training label."""

    def fit(self, texts, labels):
        self.label = Counter(labels).most_common(1)[0][0]
        return self

    def predict(self, texts):
        return [self.label for _ in texts]


# Keyword rules taken only from the "Includes" column of CATEGORY_GUIDE.md
# (word stems, matched as substrings). Deliberately NOT extended with words seen
# in validation.csv: an earlier draft did that and inflated the baseline.
KEYWORDS = {
    "Study": ["exam", "course", "tutorial", "assignment", "read", "study"],
    "Money": ["bill", "budget", "bank", "pay", "saving", "invest", "insurance", "money"],
    "Travel": ["trip", "reservation", "train", "bus", "flight", "hotel", "itinerar", "travel"],
    "Shopping": ["buy", "order", "compar", "return", "shop"],
}


class KeywordBaseline:
    """Counts keyword hits per category; falls back to the majority label."""

    def fit(self, texts, labels):
        self.fallback = Counter(labels).most_common(1)[0][0]
        return self

    def predict(self, texts):
        out = []
        for text in texts:
            t = text.lower()
            scores = {c: sum(k in t for k in kws) for c, kws in KEYWORDS.items()}
            best = max(LABELS, key=lambda c: scores[c])
            out.append(best if scores[best] > 0 else self.fallback)
        return out

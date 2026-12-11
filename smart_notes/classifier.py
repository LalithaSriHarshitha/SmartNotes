"""Note classifier: TF-IDF features + Logistic Regression (scikit-learn).

The same saved file (models/classifier.joblib) is used by the web app and the
/classify endpoint, so the app always shows what the trained model predicts.
"""
from __future__ import annotations

import re
from dataclasses import dataclass
from pathlib import Path

import joblib
import numpy as np
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import FeatureUnion, Pipeline

LABELS = ["Study", "Money", "Travel", "Shopping"]
ROOT = Path(__file__).resolve().parent.parent
MODEL_PATH = ROOT / "models" / "classifier.joblib"
SEED = 42

# A prediction is "uncertain" when the top class probability is below this.
# Chosen with evaluate_uncertainty.py (trade-off table in RESULTS.md).
DEFAULT_THRESHOLD = 0.50

# Model variants compared in train.py. "word" is the first model; the others
# are candidate fixes. train.py picks the one with the best template-grouped
# cross-validation score on train.csv (validation.csv is not used to choose).
VARIANTS = ["word", "word-stop", "char", "word+char", "word+char-stop"]


def normalize(text: str) -> str:
    """Light preprocessing shared by training and prediction.

    - lowercase
    - the rupee sign becomes the word "rupees" (the tokenizer drops symbols)
    - times, ordinal dates and numbers become placeholder tokens, so
      "10 AM" / "2 PM" and "the 25th" / "the 28th" look the same to the model
    """
    t = text.lower()
    t = t.replace("₹", " rupees ")
    t = re.sub(r"\b\d{1,2}(:\d{2})?\s*(am|pm)\b", " timetoken ", t)
    t = re.sub(r"\b\d+(st|nd|rd|th)\b", " datetoken ", t)
    t = re.sub(r"\d[\d,]*(\.\d+)?", " numtoken ", t)
    return t


def build_pipeline(variant: str = "word+char-stop") -> Pipeline:
    """Build an untrained pipeline for one of VARIANTS.

    word            word unigrams + bigrams
    word-stop       same, with English stop words ("the", "my", "on"...) removed
    char            character 2-5 grams inside word boundaries
    word+char       word n-grams + character n-grams
    word+char-stop  word n-grams without stop words + character n-grams  (final)
    """
    if variant not in VARIANTS:
        raise ValueError(f"unknown variant {variant!r}; choose from {VARIANTS}")
    stop = "english" if variant.endswith("-stop") else None
    parts = []
    if variant.startswith("word"):
        parts.append(("word", TfidfVectorizer(preprocessor=normalize, ngram_range=(1, 2),
                                              sublinear_tf=True, stop_words=stop)))
    if "char" in variant:
        parts.append(("char", TfidfVectorizer(preprocessor=normalize, analyzer="char_wb",
                                              ngram_range=(2, 5), sublinear_tf=True)))
    clf = LogisticRegression(C=10.0, max_iter=3000, random_state=SEED)
    return Pipeline([("features", FeatureUnion(parts)), ("clf", clf)])


@dataclass
class Prediction:
    category: str
    uncertain: bool
    confidence: float
    probabilities: dict[str, float]


class NoteClassifier:
    """The trained pipeline plus the uncertainty threshold."""

    def __init__(self, pipeline: Pipeline, threshold: float = DEFAULT_THRESHOLD, variant: str = ""):
        self.pipeline = pipeline
        self.threshold = threshold
        self.variant = variant

    @classmethod
    def load(cls, path: Path = MODEL_PATH) -> "NoteClassifier":
        if not path.exists():
            raise FileNotFoundError(f"No trained model at {path}. Run `python train.py` first.")
        bundle = joblib.load(path)
        return cls(bundle["pipeline"], bundle["threshold"], bundle.get("variant", ""))

    def save(self, path: Path = MODEL_PATH) -> None:
        path.parent.mkdir(parents=True, exist_ok=True)
        joblib.dump({"pipeline": self.pipeline, "threshold": self.threshold,
                     "variant": self.variant}, path)

    def predict_proba(self, texts: list[str]) -> np.ndarray:
        """Probabilities with columns in LABELS order."""
        probs = self.pipeline.predict_proba(texts)
        order = [list(self.pipeline.classes_).index(c) for c in LABELS]
        return probs[:, order]

    def predict(self, text: str) -> Prediction:
        probs = self.predict_proba([text])[0]
        best = int(np.argmax(probs))
        confidence = float(probs[best])
        return Prediction(
            category=LABELS[best],
            uncertain=confidence < self.threshold,
            confidence=round(confidence, 4),
            probabilities={c: round(float(p), 4) for c, p in zip(LABELS, probs)},
        )

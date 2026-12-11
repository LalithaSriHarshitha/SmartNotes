"""Sentence embeddings for semantic search (Version 3).

An embedding model turns a piece of text into a list of 384 numbers (a vector)
so that texts with similar *meaning* get similar vectors, even when they share
no words: "travelling" is close to "next week trip to goa".

Model: sentence-transformers/all-MiniLM-L6-v2 (about 90 MB, downloaded once from
Hugging Face on first use, then loaded from the local cache). Chosen over five
other models on the development queries; see VERSION3.md for the comparison.

Vectors are normalised to length 1, so the cosine similarity of two texts is
simply the dot product of their vectors (a number from -1 to 1; higher = closer).
"""
from __future__ import annotations

import os
from functools import lru_cache

import numpy as np

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
DIM = 384  # length of each vector

os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")  # harmless Windows warning


class Embedder:
    def __init__(self, model_name: str = MODEL_NAME):
        # Imported here so the rest of the app still works without the package.
        from sentence_transformers import SentenceTransformer
        self.model_name = model_name
        try:  # use the downloaded copy without contacting Hugging Face
            self.model = SentenceTransformer(model_name, device="cpu", local_files_only=True)
        except Exception:  # first run: download it (about 90 MB)
            self.model = SentenceTransformer(model_name, device="cpu")

    def encode(self, texts: list[str]) -> np.ndarray:
        """One row per text, float32, each row of length 1."""
        if not texts:
            return np.zeros((0, DIM), dtype=np.float32)
        return self.model.encode(list(texts), normalize_embeddings=True,
                                 convert_to_numpy=True).astype(np.float32)

    def encode_one(self, text: str) -> np.ndarray:
        return self.encode([text])[0]

    @lru_cache(maxsize=64)
    def encode_many_cached(self, texts: tuple[str, ...]) -> np.ndarray:
        """Used by the evaluation scripts, which search the same notes many times."""
        return self.encode(list(texts))


def to_blob(vector: np.ndarray) -> bytes:
    """Vector -> bytes for the SQLite BLOB column (384 x 4 bytes = 1.5 KB per note)."""
    return np.asarray(vector, dtype=np.float32).tobytes()


def from_blob(blob: bytes) -> np.ndarray:
    return np.frombuffer(blob, dtype=np.float32)


def try_load(model_name: str = MODEL_NAME) -> Embedder | None:
    """The embedder, or None if sentence-transformers or the model is unavailable
    (for example offline on first run). The app then falls back to hybrid search."""
    if os.environ.get("SMART_NOTES_SEARCH", "").lower() == "hybrid":
        return None
    return _load_once(model_name)


@lru_cache(maxsize=None)
def _load_once(model_name: str) -> Embedder | None:
    """Load the model once per process. About 10 s, almost all of it Python
    importing the transformers library; the model itself loads in under 1 s."""
    print("Loading the semantic search model (about 10 seconds)...", flush=True)
    try:
        return Embedder(model_name)
    except Exception as e:  # missing package, no network for the first download, ...
        print(f"Semantic search unavailable ({type(e).__name__}: {e}); using hybrid search.")
        return None

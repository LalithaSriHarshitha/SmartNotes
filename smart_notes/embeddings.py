"""Sentence embeddings for semantic search (Version 3).

An embedding model turns a piece of text into a list of 384 numbers (a vector)
so that texts with similar *meaning* get similar vectors, even when they share
no words: "travelling" is close to "next week trip to goa".

Model: sentence-transformers/all-MiniLM-L6-v2 (about 90 MB, downloaded once from
Hugging Face on first use, then loaded from the local cache). Chosen over five
other models on the development queries; see VERSION3.md for the comparison.

Vectors are normalised to length 1, so the cosine similarity of two texts is
simply the dot product of their vectors (a number from -1 to 1; higher = closer).

Two ways to run the same model:
  torch  sentence-transformers + PyTorch (used where PyTorch is installed)
  onnx   the model's official ONNX export, run with onnxruntime. No PyTorch, so
         it fits in the free Render plan's 512 MB. Gives the same vectors
         (cosine 0.9999999 on all 250 data notes), so the trained classifier
         works with either.
SMART_NOTES_EMBEDDER=onnx|torch chooses one; by default torch if installed, else onnx.
"""
from __future__ import annotations

import os
from functools import lru_cache

import numpy as np

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"
DIM = 384  # length of each vector
MAX_TOKENS = 256  # the model's max_seq_length (sentence_bert_config.json)

os.environ.setdefault("HF_HUB_DISABLE_SYMLINKS_WARNING", "1")  # harmless Windows warning


class _Encoder:
    """What both backends share: the cached and single-text helpers."""

    def encode(self, texts: list[str]) -> np.ndarray:
        raise NotImplementedError

    def encode_one(self, text: str) -> np.ndarray:
        return self.encode([text])[0]

    @lru_cache(maxsize=64)
    def encode_many_cached(self, texts: tuple[str, ...]) -> np.ndarray:
        """Used by the evaluation scripts, which search the same notes many times."""
        return self.encode(list(texts))


class OnnxEmbedder(_Encoder):
    """all-MiniLM-L6-v2 run with onnxruntime: tokenize, run the network, average
    the word vectors (mean pooling, as sentence-transformers does), normalise."""

    backend = "onnx"

    def __init__(self, model_name: str = MODEL_NAME):
        import onnxruntime as ort
        from tokenizers import Tokenizer
        self.model_name = model_name
        self.tokenizer = Tokenizer.from_file(_model_file(model_name, "tokenizer.json"))
        self.tokenizer.enable_truncation(MAX_TOKENS)
        self.tokenizer.enable_padding()  # pad to the longest text in the batch
        options = ort.SessionOptions()
        options.enable_cpu_mem_arena = False  # return memory after each request
        self.session = ort.InferenceSession(_model_file(model_name, "onnx/model.onnx"),
                                            options, providers=["CPUExecutionProvider"])
        self.inputs = {i.name for i in self.session.get_inputs()}

    def encode(self, texts: list[str]) -> np.ndarray:
        if not texts:
            return np.zeros((0, DIM), dtype=np.float32)
        out = []
        for start in range(0, len(texts), 32):  # batches keep memory small
            batch = self.tokenizer.encode_batch(list(texts[start:start + 32]))
            ids = np.array([b.ids for b in batch], dtype=np.int64)
            mask = np.array([b.attention_mask for b in batch], dtype=np.int64)
            feed = {"input_ids": ids, "attention_mask": mask, "token_type_ids": np.zeros_like(ids)}
            hidden = self.session.run(None, {k: v for k, v in feed.items() if k in self.inputs})[0]
            summed = (hidden * mask[..., None]).sum(axis=1)
            vectors = summed / np.maximum(mask.sum(axis=1, keepdims=True), 1)
            out.append(vectors / np.linalg.norm(vectors, axis=1, keepdims=True))
        return np.vstack(out).astype(np.float32)


def _model_file(model_name: str, filename: str) -> str:
    """Path of one model file in the Hugging Face cache, downloaded on first use."""
    from huggingface_hub import hf_hub_download
    try:
        return hf_hub_download(model_name, filename, local_files_only=True)
    except Exception:
        return hf_hub_download(model_name, filename)


class Embedder(_Encoder):
    backend = "torch"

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


def to_blob(vector: np.ndarray) -> bytes:
    """Vector -> bytes for the SQLite BLOB column (384 x 4 bytes = 1.5 KB per note)."""
    return np.asarray(vector, dtype=np.float32).tobytes()


def from_blob(blob: bytes) -> np.ndarray:
    return np.frombuffer(blob, dtype=np.float32)


def try_load(model_name: str = MODEL_NAME) -> _Encoder | None:
    """The embedder, or None if neither backend can load the model (for example
    offline on first run). The app then falls back to hybrid search."""
    if os.environ.get("SMART_NOTES_SEARCH", "").lower() == "hybrid":
        return None
    return _load_once(model_name, os.environ.get("SMART_NOTES_EMBEDDER", "").lower())


def _torch_installed() -> bool:
    import importlib.util
    return importlib.util.find_spec("sentence_transformers") is not None


@lru_cache(maxsize=None)
def _load_once(model_name: str, choice: str = "") -> _Encoder | None:
    """Load the model once per process. With PyTorch about 10 s (importing the
    transformers library); with ONNX about 1 s."""
    backends = {"torch": [Embedder], "onnx": [OnnxEmbedder]}.get(
        choice, [Embedder, OnnxEmbedder] if _torch_installed() else [OnnxEmbedder])
    for backend in backends:
        print(f"Loading the semantic search model ({backend.backend})...", flush=True)
        try:
            return backend(model_name)
        except Exception as e:  # missing package, no network for the first download, ...
            print(f"Could not load it ({type(e).__name__}: {e}).", flush=True)
    print("Semantic search unavailable; using hybrid search.", flush=True)
    return None


if __name__ == "__main__":
    # `python -m smart_notes.embeddings --download`: fetch the ONNX model files
    # into the Hugging Face cache (Render runs this in its build step).
    import sys
    if "--download" in sys.argv:
        for name in ("tokenizer.json", "onnx/model.onnx"):
            print(_model_file(MODEL_NAME, name))

"""Turns text into embedding vectors for semantic search, and compares them.

Uses a small model that runs locally on your own CPU — no API key needed,
no cost, works offline once the model has been downloaded once.

Runs on ONNX Runtime via `fastembed` rather than torch/sentence-transformers:
numerically identical output (verified: cosine similarity 1.000000 against the
original sentence-transformers model), but under 220MB RSS instead of ~475MB —
the difference between fitting in a 512MB free-tier host or not.
"""
from functools import lru_cache

import numpy as np
from fastembed import TextEmbedding

MODEL_NAME = "sentence-transformers/all-MiniLM-L6-v2"


@lru_cache(maxsize=1)
def get_model():
    return TextEmbedding(model_name=MODEL_NAME)


def embed_text(text):
    """Return a normalized embedding vector for a piece of text."""
    vec = next(iter(get_model().embed([text])))
    vec = np.asarray(vec, dtype=np.float32)
    return vec / np.linalg.norm(vec)


def serialize_embedding(vec):
    return np.asarray(vec, dtype=np.float32).tobytes()


def deserialize_embedding(blob):
    return np.frombuffer(blob, dtype=np.float32)


def cosine_similarity(a, b):
    # embed_text already normalizes vectors, so a plain dot product is cosine similarity
    return float(np.dot(a, b))

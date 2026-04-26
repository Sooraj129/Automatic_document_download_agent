"""
embedder.py — Feature 13 Step 2: Embedding Generation

Generates vector embeddings using sentence-transformers (local, no API key).
Model: all-MiniLM-L6-v2 — 384-dimensional, fast, good semantic quality.
Model is lazy-loaded and cached as a singleton.
"""
from __future__ import annotations

from typing import List

import numpy as np

_MODEL_NAME = "all-MiniLM-L6-v2"
_model = None  # Lazy singleton


def get_model():
    """Lazy-load and return the SentenceTransformer singleton."""
    global _model
    if _model is None:
        from sentence_transformers import SentenceTransformer  # lazy import
        _model = SentenceTransformer(_MODEL_NAME)
    return _model


def embed_texts(texts: List[str]) -> np.ndarray:
    """
    Embed a list of text strings.
    Returns float32 numpy array of shape (N, 384), L2-normalized
    (so inner product == cosine similarity).
    """
    model = get_model()
    embeddings = model.encode(
        texts,
        normalize_embeddings=True,
        show_progress_bar=False,
        batch_size=32,
    )
    return np.array(embeddings, dtype=np.float32)


def embed_single(text: str) -> np.ndarray:
    """
    Embed a single string.
    Returns float32 numpy array of shape (1, 384).
    """
    return embed_texts([text])

"""
vector_store.py — Feature 13 Step 3: FAISS Vector Store

Stores and retrieves document page embeddings using FAISS IndexFlatIP
(inner product on normalized vectors == cosine similarity).

Index file:    cache/faiss.index
Metadata file: cache/faiss_meta.json
"""
from __future__ import annotations

import json
import os
from dataclasses import asdict, dataclass
from pathlib import Path
from typing import List, Optional, Tuple

import numpy as np

CACHE_DIR = Path(os.getenv("BASE_PATH", r"F:\DownloadPropertyAgent\downloads")).parent / "cache"
INDEX_PATH = CACHE_DIR / "faiss.index"
META_PATH = CACHE_DIR / "faiss_meta.json"
EMBEDDING_DIM = 384  # all-MiniLM-L6-v2 output dimension

# Module-level singletons (initialized lazily)
_index = None
_meta: List["ChunkMeta"] = []


@dataclass
class ChunkMeta:
    chunk_id: int
    file_path: str
    county: str
    page_number: int
    account_number: str
    owner_name: str
    text_excerpt: str  # first 300 characters of the page


def _load() -> None:
    """Initialize or load the FAISS index and metadata from disk."""
    global _index, _meta
    import faiss  # lazy import

    CACHE_DIR.mkdir(parents=True, exist_ok=True)

    if INDEX_PATH.exists() and META_PATH.exists():
        _index = faiss.read_index(str(INDEX_PATH))
        raw = json.loads(META_PATH.read_text(encoding="utf-8"))
        _meta = [ChunkMeta(**m) for m in raw]
    else:
        _index = faiss.IndexFlatIP(EMBEDDING_DIM)
        _meta = []


def get_index():
    """Return the FAISS index, loading from disk if not yet initialized."""
    if _index is None:
        _load()
    return _index


def add_chunks(embeddings: np.ndarray, metas: List[ChunkMeta]) -> None:
    """
    Add new embedding vectors with their metadata.
    Assigns sequential chunk_ids and persists to disk immediately.
    """
    idx = get_index()
    start_id = len(_meta)
    for i, m in enumerate(metas):
        m.chunk_id = start_id + i
    _meta.extend(metas)
    idx.add(embeddings)
    _persist()


def search_similar(
    query_vec: np.ndarray, top_k: int = 5
) -> List[Tuple[ChunkMeta, float]]:
    """
    Find the top-k most similar chunks for a query vector.
    Returns list of (ChunkMeta, cosine_score) sorted by score descending.
    """
    idx = get_index()
    if idx.ntotal == 0:
        return []

    k = min(top_k, idx.ntotal)
    distances, indices = idx.search(query_vec, k)
    results: List[Tuple[ChunkMeta, float]] = []

    for dist, idx_id in zip(distances[0], indices[0]):
        if 0 <= idx_id < len(_meta):
            results.append((_meta[idx_id], float(dist)))

    return results


def rebuild_index() -> None:
    """Clear the FAISS index and metadata. Caller must re-add documents."""
    global _index, _meta
    import faiss  # lazy import

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    _index = faiss.IndexFlatIP(EMBEDDING_DIM)
    _meta = []
    _persist()


def get_total_chunks() -> int:
    """Return the total number of indexed chunks."""
    return get_index().ntotal


def _persist() -> None:
    """Write the FAISS index and metadata to disk."""
    import faiss  # lazy import

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    faiss.write_index(_index, str(INDEX_PATH))
    META_PATH.write_text(
        json.dumps([asdict(m) for m in _meta], indent=0),
        encoding="utf-8",
    )

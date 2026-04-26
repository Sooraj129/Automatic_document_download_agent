"""
hybrid_search.py — Feature 17: Hybrid Search Engine

Supports 4 search modes:
  account  — exact match on accountNumber field
  owner    — fuzzy match on ownerName (rapidfuzz token_set_ratio)
  fulltext — substring keyword search across all indexed fields
  semantic — FAISS cosine similarity (vector search)

All modes read from the Node.js-maintained search-index.json,
except semantic which queries the FAISS index directly.
"""
from __future__ import annotations

import json
import os
from pathlib import Path
from typing import List

_CACHE_DIR = Path(os.getenv("BASE_PATH", r"F:\DownloadPropertyAgent\downloads")).parent / "cache"
CACHE_FILE = _CACHE_DIR / "search-index.json"
FAISS_META_FILE = _CACHE_DIR / "faiss_meta.json"


def _load_index() -> List[dict]:
    """Load the Node.js search-index.json cache."""
    if CACHE_FILE.exists():
        try:
            return json.loads(CACHE_FILE.read_text(encoding="utf-8"))
        except json.JSONDecodeError:
            return []
    return []


def _normalize_faiss_entry(m: dict) -> dict:
    """Convert a ChunkMeta dict (snake_case) to the camelCase shape of search-index.json entries."""
    file_path = m.get("file_path", "")
    return {
        "filePath": file_path,
        "county": m.get("county", ""),
        "date": "",
        "fileName": Path(file_path).name if file_path else "",
        "accountNumber": m.get("account_number", ""),
        "ownerName": m.get("owner_name", ""),
        "parcelId": "",
        "excerpt": m.get("text_excerpt", ""),
        "page_number": m.get("page_number", 0),
    }


def _load_faiss_meta() -> List[dict]:
    """Load FAISS chunk metadata and normalize to search-index shape."""
    if not FAISS_META_FILE.exists():
        return []
    try:
        raw = json.loads(FAISS_META_FILE.read_text(encoding="utf-8"))
    except json.JSONDecodeError:
        return []
    return [_normalize_faiss_entry(m) for m in raw if isinstance(m, dict)]


def _dedupe_hits(hits: List[dict]) -> List[dict]:
    """De-duplicate by (filePath, page_number, accountNumber) — preserves the first occurrence."""
    seen: set = set()
    out: List[dict] = []
    for h in hits:
        key = (h.get("filePath", ""), h.get("page_number", 0), h.get("accountNumber", ""))
        if key in seen:
            continue
        seen.add(key)
        out.append(h)
    return out


def get_index_stats() -> dict:
    """
    Return full index statistics:
    {
        "total_pages": int,
        "total_files": int,
        "counties": {"HCAD": {"files": 250, "pages": 500}, ...},
        "county_names": ["HCAD", "Dallas", ...]
    }
    """
    index = _load_index()
    counties: dict[str, dict[str, set | int]] = {}
    all_files: set[str] = set()

    for entry in index:
        county = entry.get("county", "Unknown")
        file_name = entry.get("fileName", "")
        if county not in counties:
            counties[county] = {"files": set(), "pages": 0}
        if file_name:
            counties[county]["files"].add(file_name)
            all_files.add(file_name)
        counties[county]["pages"] += 1

    result_counties = {}
    for county, data in counties.items():
        result_counties[county] = {
            "files": len(data["files"]),
            "pages": data["pages"],
        }

    return {
        "total_pages": len(index),
        "total_files": len(all_files),
        "counties": result_counties,
        "county_names": list(counties.keys()),
    }



def search_by_account(account: str) -> List[dict]:
    """Exact (case-insensitive) match on accountNumber across both the Node search-index and FAISS chunk metadata."""
    needle = account.strip().lower()
    if not needle:
        return []
    combined = _load_index() + _load_faiss_meta()
    matches = [e for e in combined if str(e.get("accountNumber", "")).lower() == needle]
    return _dedupe_hits(matches)


def search_by_owner(name: str, threshold: int = 75) -> List[dict]:
    """
    Fuzzy match on ownerName across both the Node search-index and FAISS chunk metadata.
    Uses rapidfuzz token_set_ratio; falls back to substring search if rapidfuzz is unavailable.
    """
    combined = _load_index() + _load_faiss_meta()

    try:
        from rapidfuzz import fuzz, process as rfprocess  # lazy import

        choices = {
            i: e.get("ownerName", "")
            for i, e in enumerate(combined)
            if e.get("ownerName")
        }
        if not choices:
            return []

        matches = rfprocess.extract(
            name,
            choices,
            scorer=fuzz.token_set_ratio,
            score_cutoff=threshold,
        )
        result_ids = {m[2] for m in matches}
        return _dedupe_hits([combined[i] for i in result_ids])

    except ImportError:
        needle = name.lower()
        return _dedupe_hits(
            [e for e in combined if needle in str(e.get("ownerName", "")).lower()]
        )


def search_fulltext(query: str) -> List[dict]:
    """
    Substring keyword search across accountNumber, ownerName,
    parcelId, fileName, and excerpt fields — spanning both the Node search-index and FAISS chunk metadata.
    """
    needle = query.lower()
    if not needle:
        return []
    combined = _load_index() + _load_faiss_meta()
    searchable_fields = ["accountNumber", "ownerName", "parcelId", "fileName", "excerpt"]
    matches = [
        e for e in combined
        if any(needle in str(e.get(f, "")).lower() for f in searchable_fields)
    ]
    return _dedupe_hits(matches)


def search_semantic(query: str, top_k: int = 10) -> List[dict]:
    """
    Vector similarity search using FAISS.
    Returns dicts augmented with similarity_score.
    Returns empty list if FAISS index is empty or dependencies unavailable.
    """
    try:
        from .embedder import embed_single
        from .vector_store import search_similar

        query_vec = embed_single(query)
        hits = search_similar(query_vec, top_k=top_k)

        return [
            {
                "filePath": meta.file_path,
                "county": meta.county,
                "date": "",
                "fileName": Path(meta.file_path).name,
                "accountNumber": meta.account_number,
                "ownerName": meta.owner_name,
                "parcelId": "",
                "excerpt": meta.text_excerpt,
                "page_number": meta.page_number,
                "similarity_score": round(score, 4),
            }
            for meta, score in hits
        ]
    except Exception:
        return []


def hybrid_search(query: str, search_type: str) -> List[dict]:
    """
    Dispatch to the correct search mode.
    search_type: "account" | "owner" | "fulltext" | "semantic"
    Unknown types default to fulltext.
    """
    if search_type == "account":
        return search_by_account(query)
    elif search_type == "owner":
        return search_by_owner(query)
    elif search_type == "semantic":
        return search_semantic(query)
    else:
        return search_fulltext(query)

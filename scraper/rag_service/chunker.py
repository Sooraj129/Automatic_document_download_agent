"""
chunker.py -- Recursive character text splitter.

Thin wrapper over langchain_text_splitters.RecursiveCharacterTextSplitter
so the splitter semantics exactly match the documented spec
(chunk_size=1000, chunk_overlap=200, recursive split on paragraphs/
sentences/words).

Falls back to a local implementation if langchain_text_splitters isn't
installed, preserving behavior on machines without the dependency.
"""
from __future__ import annotations

from typing import List

_DEFAULT_SEPARATORS = ["\n\n", "\n", ". ", " ", ""]


def split_text(
    text: str,
    chunk_size: int = 1000,
    chunk_overlap: int = 200,
    separators: List[str] | None = None,
) -> List[str]:
    """Split text into overlapping chunks using the langchain splitter."""
    if not text:
        return []

    try:
        from langchain_text_splitters import RecursiveCharacterTextSplitter

        splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            separators=separators or _DEFAULT_SEPARATORS,
            length_function=len,
            is_separator_regex=False,
        )
        return [c for c in splitter.split_text(text) if c and c.strip()]
    except ImportError:
        return _fallback_split(text, chunk_size, chunk_overlap, separators)


def _fallback_split(
    text: str,
    chunk_size: int,
    chunk_overlap: int,
    separators: List[str] | None,
) -> List[str]:
    seps = separators or _DEFAULT_SEPARATORS
    chunks = _recursive_split(text, chunk_size, seps)
    return _merge_with_overlap(chunks, chunk_size, chunk_overlap)


def _recursive_split(text: str, chunk_size: int, separators: List[str]) -> List[str]:
    if len(text) <= chunk_size:
        return [text]
    if not separators:
        return [text[i : i + chunk_size] for i in range(0, len(text), chunk_size)]

    sep = separators[0]
    rest = separators[1:]
    if sep == "":
        return [text[i : i + chunk_size] for i in range(0, len(text), chunk_size)]

    parts = text.split(sep)
    results: List[str] = []
    for part in parts:
        if len(part) <= chunk_size:
            results.append(part)
        else:
            results.extend(_recursive_split(part, chunk_size, rest))
    return [r for r in results if r.strip()]


def _merge_with_overlap(
    pieces: List[str], chunk_size: int, overlap: int
) -> List[str]:
    merged: List[str] = []
    current = ""
    for piece in pieces:
        if not current:
            current = piece
        elif len(current) + len(piece) + 1 <= chunk_size:
            current = f"{current} {piece}"
        else:
            merged.append(current.strip())
            tail = current[-overlap:] if overlap > 0 else ""
            current = f"{tail} {piece}".strip()
    if current.strip():
        merged.append(current.strip())
    return merged

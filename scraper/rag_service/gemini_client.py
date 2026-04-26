"""
gemini_client.py — Google Gemini LLM integration for the RAG pipeline.

Uses the google-generativeai SDK.
Exposes two entry points mirroring deepseek_client.py:

    query_with_context(user_query, context_chunks) -> dict (RagResponse shape)
    answer_with_context(user_query, context_chunks) -> str  (plain answer)

Both degrade gracefully when GEMINI_API_KEY is unset.
"""
from __future__ import annotations

import logging
import os
import re
from typing import List

logger = logging.getLogger(__name__)

_COUNT_TERMS_RE = re.compile(r"\b(how many|count|total|number of)\b")

_model_instance = None  # Lazy singleton


def _get_model():
    """Lazy-initialize and return the Gemini GenerativeModel singleton."""
    global _model_instance
    if _model_instance is None:
        import google.generativeai as genai

        api_key = os.getenv("GEMINI_API_KEY", "")
        if not api_key:
            raise RuntimeError(
                "GEMINI_API_KEY environment variable is not set. "
                "Add it to scraper/.env or set it in your environment."
            )
        genai.configure(api_key=api_key)
        model_name = os.getenv("GEMINI_MODEL", "gemini-2.0-flash")
        _model_instance = genai.GenerativeModel(model_name)
    return _model_instance


ANSWER_SYSTEM_PROMPT = """\
You are a property document assistant. Your job is to answer the user's question \
using the retrieved property document excerpts below.

Rules:
- Answer the question directly and helpfully.
- If the user asks "how many" or about counts, count the documents/accounts \
in the context and report the number.
- Always cite the source file names.
- If the question is about a specific county, focus on documents from that county.
- Keep answers concise (2-5 sentences).
- If no relevant information is found, say so clearly."""


def _format_context(context_chunks: List[dict]) -> str:
    parts: List[str] = []
    for i, chunk in enumerate(context_chunks[:10]):
        county = chunk.get("county", "Unknown")
        account = chunk.get("accountNumber", "N/A")
        owner = chunk.get("ownerName", "N/A")
        page = chunk.get("page_number", chunk.get("page", "N/A"))
        file_name = chunk.get(
            "fileName",
            chunk.get("filePath", "").split("/")[-1].split("\\")[-1],
        )
        excerpt = chunk.get("excerpt", "")[:400]
        parts.append(
            f"[Document {i + 1}]\n"
            f"County: {county}\n"
            f"Account: {account}\n"
            f"Owner: {owner}\n"
            f"Page: {page}\n"
            f"File: {file_name}\n"
            f"Excerpt: {excerpt}"
        )
    return "\n\n".join(parts)


def _get_full_stats() -> dict | None:
    """Load full index stats for accurate counts."""
    try:
        from .hybrid_search import get_index_stats
        return get_index_stats()
    except Exception:
        return None


def _smart_fallback(user_query: str, context_chunks: List[dict]) -> str:
    """Generate a useful answer from the full document index + search results."""
    q = user_query.lower()
    stats = _get_full_stats()

    # ── County listing queries ──
    if "how many counties" in q or "which counties" in q or "list counties" in q:
        if stats and stats.get("county_names"):
            names = stats["county_names"]
            details = []
            for name in names:
                info = stats["counties"].get(name, {})
                details.append(f"  • {name}: {info.get('files', 0)} files, {info.get('pages', 0)} pages")
            return (
                f"There are {len(names)} counties in the system:\n"
                + "\n".join(details)
            )
        return "No counties found in the index."

    # ── Count / total queries ──
    if _COUNT_TERMS_RE.search(q):
        if stats:
            # Check if asking about a specific county
            for county_name, info in stats.get("counties", {}).items():
                if county_name.lower() in q:
                    return (
                        f"{county_name} has {info['files']} document(s) "
                        f"with {info['pages']} indexed page(s) in the database."
                    )
            # General total count
            total_files = stats.get("total_files", 0)
            total_pages = stats.get("total_pages", 0)
            county_count = len(stats.get("county_names", []))
            breakdown = []
            for name in stats.get("county_names", []):
                info = stats["counties"].get(name, {})
                breakdown.append(f"{name}: {info.get('files', 0)} files")
            return (
                f"Total: {total_files} documents ({total_pages} pages) "
                f"across {county_count} counties.\n"
                + ", ".join(breakdown) + "."
            )

    # ── No documents found ──
    if not context_chunks:
        return "No matching documents were found in the database."

    # ── General answer from search results ──
    unique_files = {c.get("fileName", "") for c in context_chunks}
    unique_files.discard("")
    counties = {c.get("county", "") for c in context_chunks}
    counties.discard("")

    # Account info
    accounts = set()
    owners = set()
    for c in context_chunks:
        if c.get("accountNumber"):
            accounts.add(c["accountNumber"])
        if c.get("ownerName"):
            owners.add(c["ownerName"])

    parts = []
    if accounts and len(accounts) <= 3:
        parts.append(f"Account(s): {', '.join(accounts)}")
    if owners and len(owners) <= 3:
        parts.append(f"Owner: {', '.join(list(owners)[:2])}")
    if counties:
        parts.append(f"County: {', '.join(counties)}")
    parts.append(f"Found in {len(unique_files)} document(s): {', '.join(list(unique_files)[:3])}")
    return ". ".join(parts) + "."


def query_with_context(user_query: str, context_chunks: List[dict]) -> dict:
    """Return a structured dict matching the RagResponse shape."""
    answer = answer_with_context(user_query, context_chunks)
    first = context_chunks[0] if context_chunks else {}
    return {
        "account_number": first.get("accountNumber", ""),
        "owner_name": first.get("ownerName", ""),
        "county": first.get("county", ""),
        "summary": answer,
        "page_reference": first.get("page_number", 0),
        "source_file": first.get("fileName", ""),
        "confidence": 0.8 if context_chunks else 0.0,
    }


def answer_with_context(user_query: str, context_chunks: List[dict]) -> str:
    """
    Return a plain-text answer.
    Tries Gemini LLM first, falls back to smart metadata-based answer.
    """
    # For stats/count queries about documents/files/counties, use smart fallback
    q = user_query.lower()
    stats_keywords = [
        "how many documents", "how many files", "how many pages", "how many counties",
        "total documents", "total files", "list counties", "which counties"
    ]
    if any(w in q for w in stats_keywords):
        return _smart_fallback(user_query, context_chunks)

    context_text = _format_context(context_chunks)
    if not context_text:
        return _smart_fallback(user_query, context_chunks)

    user_message = f"Retrieved context:\n{context_text}\n\nUser question: {user_query}"

    try:
        model = _get_model()
        prompt = f"{ANSWER_SYSTEM_PROMPT}\n\n{user_message}"
        response = model.generate_content(prompt)
        text = (response.text or "").strip()
        if text:
            return text
        logger.warning("Gemini returned empty response, using smart fallback")
        return _smart_fallback(user_query, context_chunks)
    except RuntimeError as exc:
        logger.warning("Gemini not configured: %s — using smart fallback", exc)
        return _smart_fallback(user_query, context_chunks)
    except Exception as exc:
        logger.error("Gemini API error: %s — using smart fallback", exc)
        return _smart_fallback(user_query, context_chunks)

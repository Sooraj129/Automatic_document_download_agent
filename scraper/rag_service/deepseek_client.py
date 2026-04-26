"""
deepseek_client.py -- DeepSeek LLM integration for the RAG pipeline.

Uses the OpenAI-compatible DeepSeek Chat API at https://api.deepseek.com.
Exposes two entry points:

    query_with_context(user_query, context_chunks) -> dict (RagResponse shape)
    answer_with_context(user_query, context_chunks) -> str (plain answer)

Both degrade gracefully when DEEPSEEK_API_KEY is unset.
"""
from __future__ import annotations

import json
import os
import re
from typing import List

_COUNT_TERMS_RE = re.compile(r"\b(how many|count|total|number of)\b")

_client = None  # Lazy singleton


def get_client():
    """Lazy-initialize and return the OpenAI-compatible DeepSeek client."""
    global _client
    if _client is None:
        from openai import OpenAI  # lazy import

        api_key = os.getenv("DEEPSEEK_API_KEY", "")
        if not api_key:
            raise RuntimeError(
                "DEEPSEEK_API_KEY environment variable is not set. "
                "Add it to scraper/.env or set it in your environment."
            )
        _client = OpenAI(
            api_key=api_key,
            base_url=os.getenv("DEEPSEEK_BASE_URL", "https://api.deepseek.com"),
        )
    return _client


STRUCT_SYSTEM_PROMPT = """\
You are a property document assistant. You analyze retrieved property appraisal \
document excerpts and answer questions about them.

ALWAYS respond with ONLY a valid JSON object in this exact format (no markdown, no extra text):
{
  "account_number": "the account number or empty string if not found",
  "owner_name": "the property owner name or empty string if not found",
  "county": "the county name",
  "summary": "a concise 1-3 sentence answer to the user's question",
  "page_reference": 1,
  "source_file": "filename.pdf",
  "confidence": 0.85
}

confidence should be between 0.0 (no relevant info found) and 1.0 (exact match found).
If no relevant documents were found, set confidence to 0.0 and explain in the summary."""


ANSWER_SYSTEM_PROMPT = """\
You are a property document assistant. Answer the user's question using ONLY the \
retrieved property document excerpts below. Always cite the source file name in \
your answer. If no relevant information is found, say so clearly. Keep answers \
concise (2-5 sentences)."""


def _format_context(context_chunks: List[dict]) -> str:
    parts: List[str] = []
    for i, chunk in enumerate(context_chunks[:5]):
        county = chunk.get("county", "Unknown")
        account = chunk.get("accountNumber", "N/A")
        owner = chunk.get("ownerName", "N/A")
        page = chunk.get("page_number", chunk.get("page", "N/A"))
        file_name = chunk.get(
            "fileName",
            chunk.get("filePath", "").split("/")[-1].split("\\")[-1],
        )
        excerpt = chunk.get("excerpt", "")[:500]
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

    # County listing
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

    # Count / total queries
    if _COUNT_TERMS_RE.search(q):
        if stats:
            for county_name, info in stats.get("counties", {}).items():
                if county_name.lower() in q:
                    return (
                        f"{county_name} has {info['files']} document(s) "
                        f"with {info['pages']} indexed page(s) in the database."
                    )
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

    if not context_chunks:
        return "No matching documents were found in the database."

    # General answer
    unique_files = {c.get("fileName", "") for c in context_chunks}
    unique_files.discard("")
    counties = {c.get("county", "") for c in context_chunks}
    counties.discard("")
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
    Tries DeepSeek LLM first, falls back to smart metadata-based answer.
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
    model = os.getenv("DEEPSEEK_MODEL", "deepseek-chat")

    try:
        client = get_client()
        completion = client.chat.completions.create(
            model=model,
            max_tokens=512,
            messages=[
                {"role": "system", "content": ANSWER_SYSTEM_PROMPT},
                {"role": "user", "content": user_message},
            ],
        )
        text = (completion.choices[0].message.content or "").strip()
        if text:
            return text
        return _smart_fallback(user_query, context_chunks)
    except RuntimeError:
        return _smart_fallback(user_query, context_chunks)
    except Exception:
        return _smart_fallback(user_query, context_chunks)


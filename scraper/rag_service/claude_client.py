"""
claude_client.py — Feature 14: Claude API Integration

Wraps the Anthropic Claude API to answer property document queries
using retrieved context chunks from the RAG pipeline.
Returns a structured JSON response matching the RagResponse schema.
"""
from __future__ import annotations

import json
import os
from typing import List, Optional

_client = None  # Lazy singleton


def get_client():
    """Lazy-initialize and return the Anthropic client singleton."""
    global _client
    if _client is None:
        import anthropic  # lazy import
        api_key = os.getenv("ANTHROPIC_API_KEY", "")
        if not api_key:
            raise RuntimeError(
                "ANTHROPIC_API_KEY environment variable is not set. "
                "Add it to scraper/.env or set it in your environment."
            )
        _client = anthropic.Anthropic(api_key=api_key)
    return _client


SYSTEM_PROMPT = """\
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


def query_with_context(user_query: str, context_chunks: List[dict]) -> dict:
    """
    Send a user query with retrieved document context to Claude.
    Returns a structured dict matching the RagResponse shape.

    Falls back to a default error response if the API call fails.
    """
    # Build the context section from retrieved chunks (cap at 5)
    context_parts = []
    for i, chunk in enumerate(context_chunks[:5]):
        county = chunk.get("county", "Unknown")
        account = chunk.get("accountNumber", "N/A")
        owner = chunk.get("ownerName", "N/A")
        page = chunk.get("page_number", chunk.get("page", "N/A"))
        file_name = chunk.get("fileName", chunk.get("filePath", "").split("/")[-1].split("\\")[-1])
        excerpt = chunk.get("excerpt", "")[:500]

        context_parts.append(
            f"[Document {i + 1}]\n"
            f"County: {county}\n"
            f"Account: {account}\n"
            f"Owner: {owner}\n"
            f"Page: {page}\n"
            f"File: {file_name}\n"
            f"Excerpt: {excerpt}"
        )

    if context_parts:
        context_text = "\n\n".join(context_parts)
        user_message = f"Retrieved context:\n{context_text}\n\nUser question: {user_query}"
    else:
        user_message = (
            f"No matching documents were found in the database.\n\n"
            f"User question: {user_query}"
        )

    model = os.getenv("CLAUDE_MODEL", "claude-3-5-haiku-20241022")

    try:
        client = get_client()
        message = client.messages.create(
            model=model,
            max_tokens=1024,
            system=SYSTEM_PROMPT,
            messages=[{"role": "user", "content": user_message}],
        )
        response_text = message.content[0].text.strip()
        return _parse_response(response_text)
    except RuntimeError:
        # API key not set — return informative fallback
        return _fallback_response(
            "Claude API is not configured. Set ANTHROPIC_API_KEY to enable AI responses.",
            context_chunks,
        )
    except Exception as exc:
        return _fallback_response(f"AI query failed: {exc}", context_chunks)


def _parse_response(response_text: str) -> dict:
    """Parse Claude's response, handling markdown code blocks gracefully."""
    text = response_text

    # Strip markdown code fences if present
    if "```json" in text:
        text = text.split("```json")[1].split("```")[0].strip()
    elif "```" in text:
        text = text.split("```")[1].split("```")[0].strip()

    try:
        return json.loads(text)
    except json.JSONDecodeError:
        # Return the raw text as the summary
        return {
            "account_number": "",
            "owner_name": "",
            "county": "",
            "summary": response_text,
            "page_reference": 0,
            "source_file": "",
            "confidence": 0.5,
        }


def _fallback_response(message: str, context_chunks: List[dict]) -> dict:
    """Build a fallback response when Claude is unavailable."""
    first = context_chunks[0] if context_chunks else {}
    return {
        "account_number": first.get("accountNumber", ""),
        "owner_name": first.get("ownerName", ""),
        "county": first.get("county", ""),
        "summary": message,
        "page_reference": first.get("page_number", 0),
        "source_file": first.get("fileName", ""),
        "confidence": 0.0,
    }

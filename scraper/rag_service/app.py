"""
app.py — FastAPI RAG Service (port 8001)

Exposes REST endpoints consumed by the Node.js backend.
Implements Features: 11, 13, 14, 15, 17, 18.

Start with: cd scraper && python -m rag_service.start
"""
from __future__ import annotations

import logging
import os
import re
import sys
from pathlib import Path

from fastapi import FastAPI, HTTPException, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import FileResponse
from pydantic import BaseModel

# ── Logging setup (Feature 18) ─────────────────────────────────────────────────
LOGS_DIR = Path(os.getenv("LOGS_DIR", r"F:\DownloadPropertyAgent\logs"))
LOGS_DIR.mkdir(parents=True, exist_ok=True)

_fmt = logging.Formatter("%(asctime)s [%(levelname)s] %(name)s: %(message)s")

_file_handler = logging.FileHandler(LOGS_DIR / "rag_service.log", encoding="utf-8")
_file_handler.setFormatter(_fmt)

_stream_handler = logging.StreamHandler(sys.stdout)
_stream_handler.setFormatter(_fmt)

logging.basicConfig(level=logging.INFO, handlers=[_file_handler, _stream_handler])
logger = logging.getLogger("rag_service")

# Structured success/error logs
_success_logger = logging.getLogger("rag.success")
_success_file = logging.FileHandler(LOGS_DIR / "success.log", encoding="utf-8")
_success_file.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
_success_logger.addHandler(_success_file)
_success_logger.setLevel(logging.INFO)

_error_logger = logging.getLogger("rag.error")
_error_file = logging.FileHandler(LOGS_DIR / "error.log", encoding="utf-8")
_error_file.setFormatter(logging.Formatter("%(asctime)s %(message)s"))
_error_logger.addHandler(_error_file)
_error_logger.setLevel(logging.ERROR)

# ── FastAPI app ────────────────────────────────────────────────────────────────
app = FastAPI(
    title="Property Document RAG Service",
    description="RAG pipeline, page extraction, hybrid search, and county validation.",
    version="1.0.0",
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_methods=["*"],
    allow_headers=["*"],
)

BASE_PATH = Path(os.getenv("BASE_PATH", r"F:\DownloadPropertyAgent\downloads"))
OUTPUT_DIR = Path(os.getenv("EXTRACTED_DIR", r"F:\DownloadPropertyAgent\output\extracted"))


# ── Request / Response models ──────────────────────────────────────────────────

class RagQueryRequest(BaseModel):
    query: str
    county: str | None = None
    account_number: str | None = None
    model: str | None = None  # "groq" (default) | "gemini" | "deepseek"


class IndexDocumentRequest(BaseModel):
    file_path: str
    county: str


class SearchRequest(BaseModel):
    query: str
    top_k: int | None = 5
    model: str | None = None  # "groq" (default) | "gemini" | "deepseek"


# ── Helper: detect account number in free text ─────────────────────────────────

_ACCOUNT_RE = re.compile(r"\b([0-9]{5,}[A-Z0-9\-]*)\b", re.IGNORECASE)

def _detect_account(text: str) -> str | None:
    m = _ACCOUNT_RE.search(text)
    return m.group(1) if m else None


# ── LLM dispatch helper ────────────────────────────────────────────────────────

def _get_llm_module(model_name: str | None):
    """Return the appropriate LLM client module based on model_name."""
    key = (model_name or "").lower()
    if key.startswith("gemini"):
        from . import gemini_client
        return gemini_client
    if key.startswith("deepseek"):
        from . import deepseek_client
        return deepseek_client
    # Default to Groq (DeepSeek + Gemini free plans expired).
    from . import groq_client
    return groq_client


# ── Endpoints ──────────────────────────────────────────────────────────────────

@app.get("/health")
async def health():
    """Service health check."""
    return {"ok": True, "service": "rag"}


@app.get("/models")
async def list_models():
    """Return available LLM models."""
    return {
        "models": [
            {"id": "deepseek", "name": "DeepSeek", "description": "DeepSeek Chat API"},
            {"id": "gemini", "name": "Gemini", "description": "Google Gemini API"},
            {"id": "groq", "name": "Groq", "description": "Groq (Llama 3.3 70B)"},
        ]
    }


@app.get("/stats")
async def index_stats():
    """Return document index statistics — total counts per county."""
    try:
        from .hybrid_search import get_index_stats
        return get_index_stats()
    except Exception as exc:
        logger.error("Stats failed: %s", exc)
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/rag/query")
async def rag_query(req: RagQueryRequest):
    """
    Feature 14: RAG chatbot query.
    1. Detect account/county → select best search mode
    2. Retrieve context chunks via hybrid search
    3. Pass context to Claude → return structured response
    """
    try:
        from .hybrid_search import hybrid_search

        llm = _get_llm_module(req.model)

        # Determine search strategy
        account = req.account_number or _detect_account(req.query)
        context_chunks = []

        if account:
            context_chunks = hybrid_search(account, "account")
            # Fallback: the account may only appear in the chunk excerpt
            # (e.g. multi-account batch PDFs indexed before per-page extraction).
            if not context_chunks:
                context_chunks = hybrid_search(account, "fulltext")

        if not context_chunks and req.county:
            semantic_hits = hybrid_search(req.query, "semantic")
            context_chunks = [
                h for h in semantic_hits
                if h.get("county", "").lower() == req.county.lower()
            ]

        if not context_chunks:
            context_chunks = hybrid_search(req.query, "semantic")

        if not context_chunks:
            context_chunks = hybrid_search(req.query, "fulltext")

        result = llm.query_with_context(req.query, context_chunks)
        _success_logger.info("RAG_QUERY model=%s account=%s county=%s hits=%d", req.model, account, req.county, len(context_chunks))
        return result

    except Exception as exc:
        _error_logger.error("RAG_QUERY_FAILED query=%r error=%s", req.query, exc)
        logger.error("RAG query failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/extract-page")
async def extract_page(account: str = Query(..., description="Account number to locate")):
    """
    Feature 15: Find the page containing account number and extract it as a PDF.
    Walks downloads/ recursively to find the source document.
    """
    try:
        from .pdf_extractor import find_page_with_account, extract_page_as_pdf

        found_pdf: str | None = None
        found_page: int | None = None

        for pdf_path in BASE_PATH.rglob("*.pdf"):
            page_num = find_page_with_account(str(pdf_path), account)
            if page_num is not None:
                found_pdf = str(pdf_path)
                found_page = page_num
                break

        if not found_pdf or not found_page:
            raise HTTPException(
                status_code=404,
                detail=f"No document found containing account number '{account}'",
            )

        output_path = extract_page_as_pdf(found_pdf, found_page, account)
        _success_logger.info("EXTRACT_PAGE account=%s page=%d source=%s", account, found_page, found_pdf)

        return {
            "account": account,
            "source_file": Path(found_pdf).name,
            "page_number": found_page,
            "output_path": str(output_path),
            "relative_output": f"output/extracted/{output_path.name}",
        }

    except HTTPException:
        raise
    except Exception as exc:
        _error_logger.error("EXTRACT_PAGE_FAILED account=%s error=%s", account, exc)
        logger.error("Page extraction failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/extract-page/download")
async def download_extracted_page(account: str = Query(...)):
    """
    Serve the most recently extracted page PDF for an account.
    Call /extract-page first to generate it.
    """
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    safe_account = re.sub(r"[^A-Za-z0-9_\-]", "_", account)
    matches = sorted(
        OUTPUT_DIR.glob(f"account_{safe_account}_page_*.pdf"),
        key=lambda p: p.stat().st_mtime,
        reverse=True,
    )
    if not matches:
        raise HTTPException(
            status_code=404,
            detail="Extracted page not found. Call GET /extract-page first.",
        )
    return FileResponse(
        str(matches[0]),
        media_type="application/pdf",
        filename=matches[0].name,
    )


@app.post("/index-document")
async def index_document(req: IndexDocumentRequest):
    """
    Index a single PDF document into the FAISS vector store.
    Called automatically by the Node.js backend when new PDFs are downloaded.
    """
    try:
        from .pdf_extractor import extract_text_by_page
        from .embedder import embed_texts
        from .vector_store import add_chunks, ChunkMeta

        doc = extract_text_by_page(req.file_path)
        kept_pages = [p for p in doc.pages if p.text.strip()]
        texts = [p.text for p in kept_pages]

        if not texts:
            return {"indexed": 0, "message": "No text content found in document"}

        embeddings = embed_texts(texts)
        metas = [
            ChunkMeta(
                chunk_id=0,  # assigned by add_chunks
                file_path=req.file_path,
                county=req.county,
                page_number=page.page_number,
                account_number=page.account_number or doc.account_number,
                owner_name=doc.owner_name,
                text_excerpt=page.text[:300],
            )
            for page in kept_pages
        ]
        add_chunks(embeddings, metas)

        _success_logger.info(
            "INDEXED county=%s pages=%d file=%s", req.county, len(texts), req.file_path
        )
        return {"indexed": len(texts), "file": req.file_path}

    except Exception as exc:
        _error_logger.error("INDEX_FAILED file=%s error=%s", req.file_path, exc)
        logger.error("Indexing failed for %s: %s", req.file_path, exc, exc_info=True)
        raise HTTPException(status_code=500, detail=f"Indexing failed: {exc}")


@app.get("/search/hybrid")
async def hybrid_search_endpoint(
    q: str = Query(..., description="Search query"),
    type: str = Query("fulltext", description="account | owner | fulltext | semantic"),
    county: str | None = Query(None, description="Filter by county name"),
):
    """
    Feature 17: Hybrid search across all 4 modes.
    Results can be optionally filtered by county.
    """
    valid_types = {"account", "owner", "fulltext", "semantic"}
    if type not in valid_types:
        raise HTTPException(
            status_code=400,
            detail=f"type must be one of: {', '.join(sorted(valid_types))}",
        )

    try:
        from .hybrid_search import hybrid_search
        results = hybrid_search(q, type)

        if county:
            results = [
                r for r in results
                if r.get("county", "").lower() == county.lower()
            ]

        return {"query": q, "type": type, "count": len(results), "hits": results}

    except Exception as exc:
        logger.error("Hybrid search failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/ingest")
async def ingest_all():
    """
    Walk BASE_PATH (downloads/<county>/<date>/*.pdf), extract text with
    pdfplumber + OCR fallback, chunk, embed, and add to FAISS.

    Returns a summary { indexed_files, indexed_chunks, skipped_files, errors }.
    """
    try:
        from .pdf_extract_v2 import extract_text_by_page
        from .chunker import split_text
        from .embedder import embed_texts
        from .vector_store import add_chunks, ChunkMeta

        if not BASE_PATH.exists():
            raise HTTPException(
                status_code=500,
                detail=f"BASE_PATH does not exist: {BASE_PATH}",
            )

        indexed_files = 0
        indexed_chunks = 0
        skipped_files = 0
        errors: list[dict] = []

        for pdf_path in BASE_PATH.rglob("*.pdf"):
            try:
                # Derive county from path: downloads/<County>/<date>/file.pdf
                try:
                    rel = pdf_path.relative_to(BASE_PATH)
                    county = rel.parts[0] if rel.parts else ""
                except ValueError:
                    county = ""

                doc = extract_text_by_page(str(pdf_path))
                page_texts = [p for p in doc.pages if p.text.strip()]
                if not page_texts:
                    skipped_files += 1
                    continue

                texts: list[str] = []
                metas: list[ChunkMeta] = []
                for page in page_texts:
                    page_account = page.account_number or doc.account_number
                    for chunk in split_text(page.text, 1000, 200):
                        texts.append(chunk)
                        metas.append(
                            ChunkMeta(
                                chunk_id=0,
                                file_path=str(pdf_path),
                                county=county or doc.county,
                                page_number=page.page_number,
                                account_number=page_account,
                                owner_name=doc.owner_name,
                                text_excerpt=chunk[:300],
                            )
                        )

                if not texts:
                    skipped_files += 1
                    continue

                embeddings = embed_texts(texts)
                add_chunks(embeddings, metas)
                indexed_files += 1
                indexed_chunks += len(texts)
                _success_logger.info(
                    "INGEST_FILE file=%s chunks=%d county=%s",
                    pdf_path.name, len(texts), county,
                )
            except Exception as exc:
                errors.append({"file": str(pdf_path), "error": str(exc)})
                _error_logger.error("INGEST_FILE_FAILED file=%s error=%s", pdf_path, exc)

        _success_logger.info(
            "INGEST_COMPLETE files=%d chunks=%d skipped=%d errors=%d",
            indexed_files, indexed_chunks, skipped_files, len(errors),
        )
        return {
            "indexed_files": indexed_files,
            "indexed_chunks": indexed_chunks,
            "skipped_files": skipped_files,
            "errors": errors,
        }
    except HTTPException:
        raise
    except Exception as exc:
        logger.error("Ingest failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail=str(exc))


@app.post("/search")
async def search(req: SearchRequest):
    """
    RAG search:
    1. Semantic vector search (fallback to fulltext if empty).
    2. Pass retrieved chunks to DeepSeek for a synthesized answer.
    3. Return { answer, documents: [{file_name, file_path, matched_text, score}] }.
    """
    try:
        from .hybrid_search import hybrid_search

        llm = _get_llm_module(req.model)
        top_k = max(1, min(req.top_k or 5, 20))

        account = _detect_account(req.query)
        hits: list[dict] = []
        if account:
            hits = hybrid_search(account, "account")
            if not hits:
                hits = hybrid_search(account, "fulltext")

        if not hits:
            hits = hybrid_search(req.query, "semantic") or []
        if not hits:
            hits = hybrid_search(req.query, "fulltext") or []

        hits = hits[:top_k]

        documents = []
        for h in hits:
            file_path = h.get("filePath") or h.get("file_path") or ""
            file_name = h.get("fileName") or (
                Path(file_path).name if file_path else ""
            )
            score = h.get("similarity_score")
            if score is None:
                score = h.get("score", 0.0)
            documents.append(
                {
                    "file_name": file_name,
                    "file_path": file_path,
                    "county": h.get("county", ""),
                    "page_number": h.get("page_number"),
                    "account_number": h.get("accountNumber", ""),
                    "owner_name": h.get("ownerName", ""),
                    "matched_text": (h.get("excerpt") or "")[:600],
                    "score": round(float(score), 4) if score else 0.0,
                }
            )

        answer = llm.answer_with_context(req.query, hits)
        _success_logger.info(
            "SEARCH model=%s query=%r hits=%d account=%s", req.model, req.query, len(hits), account
        )
        return {
            "query": req.query,
            "answer": answer,
            "documents": documents,
        }
    except Exception as exc:
        _error_logger.error("SEARCH_FAILED query=%r error=%s", req.query, exc)
        logger.error("Search failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail=str(exc))


@app.get("/download")
async def download_pdf(file: str = Query(..., description="Absolute or relative PDF path")):
    """
    Serve a PDF from BASE_PATH. Accepts either a relative path
    (downloads/<county>/<date>/x.pdf) or an absolute path inside BASE_PATH.
    Rejects any path that escapes BASE_PATH.
    """
    raw = file.replace("\\", "/").strip()
    if not raw:
        raise HTTPException(status_code=400, detail="file parameter is required")

    candidate = Path(raw)
    if not candidate.is_absolute():
        candidate = BASE_PATH / raw
        # Strip a leading "downloads/" if the caller included it
        if not candidate.exists():
            parts = Path(raw).parts
            if parts and parts[0].lower() == "downloads":
                candidate = BASE_PATH.joinpath(*parts[1:])

    try:
        resolved = candidate.resolve(strict=False)
        base_resolved = BASE_PATH.resolve(strict=False)
        resolved.relative_to(base_resolved)  # raises if outside BASE_PATH
    except Exception:
        raise HTTPException(status_code=400, detail="path is outside BASE_PATH")

    if not resolved.exists() or not resolved.is_file():
        raise HTTPException(status_code=404, detail=f"File not found: {file}")

    if resolved.suffix.lower() != ".pdf":
        raise HTTPException(status_code=400, detail="Only PDF files are served")

    return FileResponse(
        str(resolved),
        media_type="application/pdf",
        filename=resolved.name,
    )


@app.get("/county/validate")
async def county_validate():
    """
    Feature 11: Validate all county websites and return their access status.
    Each county is probed and marked FREE / LIMITED / BLOCKED / UNKNOWN.
    """
    try:
        # Import from parent package (requires running as python -m rag_service.start)
        import importlib
        validator = importlib.import_module("county_validator")
        validations = validator.validate_all()
        return [
            {
                "name": v.name,
                "base_url": v.base_url,
                "validation_status": v.status,
                "http_status": v.http_code,
                "requires_login": v.requires_login,
                "has_antibot": v.has_antibot,
                "checked_at": v.checked_at,
            }
            for v in validations
        ]
    except Exception as exc:
        logger.error("County validation failed: %s", exc, exc_info=True)
        raise HTTPException(status_code=500, detail=str(exc))

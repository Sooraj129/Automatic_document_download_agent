"""
pdf_extract_v2.py -- pdfplumber + OCR text extraction.

Extracts per-page text using pdfplumber. Pages whose extracted text is
empty (likely scanned images) fall back to pytesseract OCR via
pdf2image rasterization.

Exposes the same DocumentText / PageText shape as pdf_extractor.py so
vector_store and downstream callers are unchanged.

Requires on the host:
    - Tesseract OCR binary (for pytesseract)
    - Poppler (for pdf2image)
Missing binaries are logged as warnings; text falls back to whatever
pdfplumber managed to extract (possibly empty).
"""
from __future__ import annotations

import logging
from pathlib import Path
from typing import List

from .pdf_extractor import (
    DocumentText,
    PageText,
    _extract_account,
    _extract_county_from_path,
    _extract_owner,
)

logger = logging.getLogger("rag_service.pdf_extract_v2")

OCR_MIN_CHARS = 30  # below this, treat the page as scanned and OCR it
OCR_DPI = 200


def extract_text_by_page(pdf_path: str) -> DocumentText:
    """
    Extract per-page text with pdfplumber, falling back to OCR for
    empty / near-empty pages. Returns a fully-populated DocumentText.
    """
    path = Path(pdf_path)
    pages: List[PageText] = []
    full_text_parts: List[str] = []

    try:
        import pdfplumber  # lazy import
    except ImportError as exc:
        logger.error("pdfplumber is not installed: %s", exc)
        raise

    with pdfplumber.open(str(path)) as pdf:
        total = len(pdf.pages)
        for i, page in enumerate(pdf.pages):
            try:
                text = page.extract_text() or ""
            except Exception as exc:
                logger.warning("pdfplumber failed on %s page %d: %s", path.name, i + 1, exc)
                text = ""

            if len(text.strip()) < OCR_MIN_CHARS:
                ocr_text = _ocr_page(str(path), i + 1)
                if ocr_text:
                    text = ocr_text

            pages.append(
                PageText(
                    page_number=i + 1,
                    text=text,
                    char_count=len(text),
                    account_number=_extract_account(text),
                )
            )
            full_text_parts.append(text)

    full_text = "\n".join(full_text_parts)

    return DocumentText(
        file_path=str(path),
        county=_extract_county_from_path(path),
        total_pages=len(pages),
        pages=pages,
        account_number=_extract_account(full_text),
        owner_name=_extract_owner(full_text),
    )


def _ocr_page(pdf_path: str, page_number: int) -> str:
    """Rasterize a single page and run Tesseract OCR on it."""
    try:
        from pdf2image import convert_from_path  # lazy
        import pytesseract  # lazy
    except ImportError as exc:
        logger.warning(
            "OCR unavailable (install pdf2image + pytesseract): %s", exc
        )
        return ""

    try:
        images = convert_from_path(
            pdf_path,
            dpi=OCR_DPI,
            first_page=page_number,
            last_page=page_number,
        )
        if not images:
            return ""
        return pytesseract.image_to_string(images[0]) or ""
    except Exception as exc:
        logger.warning(
            "OCR failed for %s page %d: %s (is Tesseract/Poppler on PATH?)",
            pdf_path,
            page_number,
            exc,
        )
        return ""

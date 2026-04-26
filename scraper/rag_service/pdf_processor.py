"""
pdf_processor.py -- PDF text extraction with OCR fallback.

Uses pdfplumber for text-based PDFs.
Falls back to pytesseract + pdf2image for scanned (image-only) PDFs.

Requires (on Windows):
  - Tesseract OCR installed:   https://github.com/UB-Mannheim/tesseract/wiki
  - Poppler for pdf2image:     https://github.com/oschwartz10612/poppler-windows/releases
"""
from __future__ import annotations

import os
from dataclasses import dataclass
from pathlib import Path
from typing import List


@dataclass
class PageText:
    page_number: int  # 1-indexed
    text: str


def extract_text_pages(pdf_path: Path) -> List[PageText]:
    """
    Extract text from every page of a PDF.
    Tries pdfplumber first; if a page has no text layer, falls back to OCR.
    """
    import pdfplumber  # lazy import

    pages: List[PageText] = []

    with pdfplumber.open(str(pdf_path)) as pdf:
        for i, page in enumerate(pdf.pages, start=1):
            text = (page.extract_text() or "").strip()
            if not text:
                # Scanned/image PDF — fall back to OCR for this page only
                text = _ocr_page(pdf_path, i)
            pages.append(PageText(page_number=i, text=text))

    return pages


def _ocr_page(pdf_path: Path, page_number: int) -> str:
    """Run OCR on a single PDF page. Returns extracted text or empty string."""
    try:
        import pytesseract  # lazy import
        from pdf2image import convert_from_path  # lazy import

        # Optional: point at the Tesseract binary if not on PATH
        tess_cmd = os.getenv("TESSERACT_CMD")
        if tess_cmd:
            pytesseract.pytesseract.tesseract_cmd = tess_cmd

        # Optional: poppler path for Windows
        poppler_path = os.getenv("POPPLER_PATH")

        kwargs = {"first_page": page_number, "last_page": page_number, "dpi": 200}
        if poppler_path:
            kwargs["poppler_path"] = poppler_path

        images = convert_from_path(str(pdf_path), **kwargs)
        if not images:
            return ""
        return pytesseract.image_to_string(images[0]).strip()
    except Exception as e:
        print(f"[OCR] Failed for {pdf_path.name} page {page_number}: {e}")
        return ""


def extract_full_text(pdf_path: Path) -> str:
    """Convenience: return concatenated text of all pages."""
    return "\n\n".join(p.text for p in extract_text_pages(pdf_path) if p.text)

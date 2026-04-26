"""
pdf_extractor.py — Features 13 (Step 1) + 15

Extracts text from PDFs page-by-page using PyMuPDF (fitz).
Also extracts single pages as separate PDF files (Feature 15).
"""
from __future__ import annotations

import os
import re
from dataclasses import dataclass, field
from pathlib import Path
from typing import List, Optional

import fitz  # PyMuPDF

# Output directory for extracted single-page PDFs
OUTPUT_DIR = Path(
    os.getenv("EXTRACTED_DIR", r"F:\DownloadPropertyAgent\output\extracted")
)


@dataclass
class PageText:
    page_number: int   # 1-indexed
    text: str
    char_count: int
    account_number: str = ""  # per-page account, for multi-account batch PDFs


@dataclass
class DocumentText:
    file_path: str
    county: str
    total_pages: int
    pages: List[PageText] = field(default_factory=list)
    account_number: str = ""
    owner_name: str = ""


def extract_text_by_page(pdf_path: str) -> DocumentText:
    """
    Open a PDF and extract text from each page individually.
    Returns a DocumentText with per-page content and extracted metadata.
    """
    path = Path(pdf_path)
    doc = fitz.open(str(path))
    pages: List[PageText] = []
    full_text = ""

    for page_num in range(len(doc)):
        page = doc[page_num]
        text = page.get_text("text")
        pages.append(
            PageText(
                page_number=page_num + 1,
                text=text,
                char_count=len(text),
                account_number=_extract_account(text),
            )
        )
        full_text += text

    doc.close()

    # Derive county from path structure: .../downloads/<County>/<date>/file.pdf
    county = _extract_county_from_path(path)
    account = _extract_account(full_text)
    owner = _extract_owner(full_text)

    return DocumentText(
        file_path=str(path),
        county=county,
        total_pages=len(pages),
        pages=pages,
        account_number=account,
        owner_name=owner,
    )


def find_page_with_account(pdf_path: str, account_number: str) -> Optional[int]:
    """
    Scan each page of the PDF for the given account number.
    Returns the 1-indexed page number on first match, or None if not found.
    """
    doc_text = extract_text_by_page(pdf_path)
    needle = account_number.strip().lower()
    for page in doc_text.pages:
        if needle in page.text.lower():
            return page.page_number
    return None


def extract_page_as_pdf(source_pdf: str, page_number: int, account: str) -> Path:
    """
    Extract a single page from source_pdf and save it to OUTPUT_DIR.
    File is named: account_{account}_page_{page_number}.pdf
    Returns the output Path.
    """
    OUTPUT_DIR.mkdir(parents=True, exist_ok=True)
    safe_account = re.sub(r"[^A-Za-z0-9_\-]", "_", account)
    output_name = f"account_{safe_account}_page_{page_number}.pdf"
    output_path = OUTPUT_DIR / output_name

    src = fitz.open(source_pdf)
    out = fitz.open()
    out.insert_pdf(src, from_page=page_number - 1, to_page=page_number - 1)
    out.save(str(output_path))
    out.close()
    src.close()

    return output_path


# ── Private helpers ────────────────────────────────────────────────────────────

def _extract_county_from_path(path: Path) -> str:
    """Infer county from the downloads/<County>/<date>/ path structure."""
    parts = path.parts
    for i, part in enumerate(parts):
        if part.lower() == "downloads" and i + 1 < len(parts):
            return parts[i + 1]
    return ""


def _extract_account(text: str) -> str:
    """Extract account number from PDF text using common patterns."""
    patterns = [
        r"account\s*(?:number|no\.?)\s*[:\-]?\s*([A-Z0-9\-]{5,})",
        r"acct\s*[:\-#]?\s*([A-Z0-9\-]{5,})",
        r"\bR\d{9}\b",                         # common Texas account format
    ]
    for pat in patterns:
        m = re.search(pat, text, re.IGNORECASE)
        if m:
            return m.group(1).strip() if m.lastindex else m.group(0).strip()
    return ""


def _extract_owner(text: str) -> str:
    """Extract property owner name from PDF text."""
    patterns = [
        r"(?:owner\s*name|property\s*owner)\s*[:\-]?\s*([A-Z][A-Z\s,\.'\-]+?)(?=\s{2,}|\n|account|parcel|$)",
        r"(?:owner|taxpayer)\s*[:\-]\s*([A-Z][A-Z\s,\.'\-]{3,40})",
    ]
    for pat in patterns:
        m = re.search(pat, text, re.IGNORECASE)
        if m:
            return m.group(1).strip()
    return ""

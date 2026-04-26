"""Shared helpers for county scrapers.

The file system is the only source of truth: each scraper saves PDFs into
``BASE_PATH/<County>/<YYYY-MM-DD>/`` and skips files that already exist.
After every run a small report is POSTed to the backend so the dashboard
can show last-run counts.
"""
from __future__ import annotations

import hashlib
import logging
import os
import sys
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Iterable, List, Optional

import requests

BASE_PATH = Path(os.getenv("BASE_PATH", r"F:\DownloadPropertyAgent-2data\downloads"))
LOGS_DIR = Path(os.getenv("LOGS_DIR", r"F:\DownloadPropertyAgent-2data\logs"))
BACKEND_URL = os.getenv("BACKEND_URL", "http://localhost:5000")
HEADLESS = os.getenv("HEADLESS", "true").lower() != "false"


def get_save_path(county: str) -> Path:
    """Return BASE_PATH/<county>/<YYYY-MM-DD>/, creating it if missing."""
    date_str = datetime.now().strftime("%Y-%m-%d")
    path = BASE_PATH / county / date_str
    path.mkdir(parents=True, exist_ok=True)
    return path


def get_logger(county: str) -> logging.Logger:
    LOGS_DIR.mkdir(parents=True, exist_ok=True)
    logger = logging.getLogger(f"scraper.{county}")
    if logger.handlers:
        return logger
    logger.setLevel(logging.INFO)

    fh = logging.FileHandler(LOGS_DIR / f"{county}.log", encoding="utf-8")
    fh.setFormatter(logging.Formatter("%(asctime)s [%(levelname)s] %(message)s"))
    logger.addHandler(fh)

    sh = logging.StreamHandler(sys.stdout)
    sh.setFormatter(logging.Formatter("%(message)s"))
    logger.addHandler(sh)
    return logger


def safe_filename(name: str) -> str:
    bad = '<>:"/\\|?*'
    cleaned = "".join("_" if c in bad else c for c in name).strip()
    return cleaned or "document.pdf"


def file_hash(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def save_pdf(
    county: str,
    file_name: str,
    data: bytes,
    *,
    dedupe_by_hash: bool = False,
) -> Optional[Path]:
    """Save bytes to disk. Returns the new path, or None if skipped/duplicate."""
    target_dir = get_save_path(county)
    target = target_dir / safe_filename(file_name)

    if target.exists():
        return None

    if dedupe_by_hash:
        digest = file_hash(data)
        for existing in target_dir.glob("*.pdf"):
            if file_hash(existing.read_bytes()) == digest:
                return None

    target.write_bytes(data)
    return target


@dataclass
class RunReport:
    county: str
    new_files: int = 0
    failed: int = 0
    saved_paths: List[Path] = field(default_factory=list)

    def to_payload(self) -> dict:
        return {
            "county": self.county,
            "newFiles": self.new_files,
            "failed": self.failed,
            "timestamp": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
        }


def post_report(report: RunReport, logger: logging.Logger) -> None:
    try:
        requests.post(
            f"{BACKEND_URL}/api/county/report",
            json=report.to_payload(),
            timeout=5,
        )
    except Exception as exc:  # pragma: no cover — network failures must not crash
        logger.warning("Failed to post report: %s", exc)


def download_with_session(
    urls: Iterable[str],
    cookies: list,
    referer: str,
    county: str,
    logger: logging.Logger,
) -> RunReport:
    """Download a list of PDF URLs reusing browser session cookies."""
    session = requests.Session()
    for cookie in cookies:
        session.cookies.set(
            cookie["name"], cookie["value"], domain=cookie.get("domain")
        )
    headers = {"User-Agent": "Mozilla/5.0", "Referer": referer}

    report = RunReport(county=county)
    for url in urls:
        try:
            file_name = safe_filename(url.split("?")[0].split("/")[-1] or "document.pdf")
            if not file_name.lower().endswith(".pdf"):
                file_name += ".pdf"

            response = session.get(url, headers=headers, timeout=60)
            response.raise_for_status()

            if "pdf" not in response.headers.get("Content-Type", "").lower():
                logger.info("Skip non-PDF: %s", file_name)
                report.failed += 1
                continue

            saved = save_pdf(county, file_name, response.content)
            if saved:
                report.new_files += 1
                report.saved_paths.append(saved)
                logger.info("Saved %s", saved)
            else:
                logger.info("Already exists: %s", file_name)
        except Exception as exc:
            report.failed += 1
            logger.exception("Download failed for %s: %s", url, exc)
    return report

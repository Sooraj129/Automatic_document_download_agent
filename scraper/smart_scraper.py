"""
smart_scraper.py — Feature 12: Smart Scraping Engine

Provides a SmartScraper class with a 3-level fallback chain:
  1. requests.get()         — direct HTTP (fastest)
  2. Playwright headless    — for JS-rendered pages
  3. Exponential backoff retry at each level

Also enforces rate limiting between requests and provides
per-URL error isolation via download_many().
"""
from __future__ import annotations

import asyncio
import logging
import time
from dataclasses import dataclass
from typing import List, Optional

import requests

from common import get_logger, save_pdf, RunReport

logger = logging.getLogger(__name__)


@dataclass
class ScrapeConfig:
    county: str
    url: str
    max_retries: int = 3
    base_delay: float = 2.0        # exponential backoff base (seconds)
    rate_limit_delay: float = 1.5  # minimum seconds between requests
    use_playwright_fallback: bool = True


class SmartScraper:
    """
    Download PDFs with a tiered fallback strategy and rate limiting.
    """

    def __init__(self, config: ScrapeConfig) -> None:
        self.config = config
        self.logger = get_logger(config.county)
        self._last_request_time: float = 0.0

    # ── Rate limiting ──────────────────────────────────────────────────────

    def _rate_limit(self) -> None:
        """Block until the minimum inter-request delay has elapsed."""
        elapsed = time.monotonic() - self._last_request_time
        wait = self.config.rate_limit_delay - elapsed
        if wait > 0:
            time.sleep(wait)
        self._last_request_time = time.monotonic()

    def _backoff(self, attempt: int) -> float:
        """Return exponential backoff delay for a given retry attempt."""
        return self.config.base_delay * (2 ** attempt)

    # ── Tier 1: direct requests ────────────────────────────────────────────

    def fetch_with_requests(self, url: str) -> Optional[bytes]:
        """Try a direct HTTP GET. Returns PDF bytes or None on failure."""
        headers = {
            "User-Agent": (
                "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
                "AppleWebKit/537.36 (KHTML, like Gecko) "
                "Chrome/124.0.0.0 Safari/537.36"
            )
        }
        for attempt in range(self.config.max_retries):
            self._rate_limit()
            try:
                resp = requests.get(url, headers=headers, timeout=30)
                resp.raise_for_status()
                content_type = resp.headers.get("Content-Type", "").lower()
                if "pdf" in content_type or url.lower().endswith(".pdf"):
                    self.logger.info(
                        "[requests] Downloaded %s (attempt %d)", url, attempt + 1
                    )
                    return resp.content
                self.logger.debug("[requests] Non-PDF content-type for %s: %s", url, content_type)
                return None
            except requests.RequestException as exc:
                delay = self._backoff(attempt)
                self.logger.warning(
                    "[requests] Attempt %d failed for %s: %s. Retry in %.1fs",
                    attempt + 1, url, exc, delay,
                )
                if attempt < self.config.max_retries - 1:
                    time.sleep(delay)
        return None

    # ── Tier 2: Playwright headless browser ───────────────────────────────

    async def fetch_with_playwright(self, url: str) -> Optional[bytes]:
        """Use Playwright to load JS-rendered pages and capture PDF bytes."""
        try:
            from playwright.async_api import async_playwright  # lazy import
        except ImportError:
            self.logger.warning("[playwright] Not installed — skipping fallback")
            return None

        async with async_playwright() as p:
            browser = await p.chromium.launch(headless=True)
            try:
                page = await browser.new_page()
                self._rate_limit()
                response = await page.goto(
                    url, wait_until="networkidle", timeout=30_000
                )
                if response and response.status == 200:
                    content_type = response.headers.get("content-type", "").lower()
                    if "pdf" in content_type or url.lower().endswith(".pdf"):
                        body = await response.body()
                        self.logger.info("[playwright] Downloaded %s", url)
                        return body
            except Exception as exc:
                self.logger.error("[playwright] Failed %s: %s", url, exc)
            finally:
                await browser.close()
        return None

    # ── Main download API ─────────────────────────────────────────────────

    async def download(self, url: str) -> Optional[bytes]:
        """
        Download a single URL.
        1. Try requests — if that returns None (non-PDF or all retries failed)
        2. Fall back to Playwright headless browser.
        """
        data = self.fetch_with_requests(url)
        if data is not None:
            return data

        if self.config.use_playwright_fallback:
            self.logger.info(
                "Falling back to Playwright for %s", url
            )
            data = await self.fetch_with_playwright(url)

        return data

    async def download_many(self, urls: List[str], county: str) -> RunReport:
        """
        Download a list of PDF URLs with per-URL error isolation.
        One failed URL never stops others from being attempted.
        Returns a RunReport with totals.
        """
        report = RunReport(county=county)
        for url in urls:
            try:
                data = await self.download(url)
                if data:
                    # Derive filename from URL, ensure .pdf extension
                    raw_name = url.split("?")[0].split("/")[-1] or "document"
                    file_name = raw_name if raw_name.lower().endswith(".pdf") else raw_name + ".pdf"
                    saved = save_pdf(county, file_name, data)
                    if saved:
                        report.new_files += 1
                        report.saved_paths.append(saved)
                        self.logger.info("Saved %s", saved)
                    else:
                        self.logger.debug("Already exists: %s", file_name)
                else:
                    report.failed += 1
                    self.logger.warning("No PDF data received for %s", url)
            except Exception as exc:
                report.failed += 1
                self.logger.exception("Unhandled error for %s: %s", url, exc)
        return report

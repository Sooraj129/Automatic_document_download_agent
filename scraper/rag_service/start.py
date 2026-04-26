"""
start.py — RAG Service Entry Point

Start the FastAPI RAG service with:
    cd scraper
    python -m rag_service.start

The service listens on port 8001 by default.
Override with env var: RAG_PORT=8001
"""
from __future__ import annotations

import os
import sys
from pathlib import Path

# Ensure the scraper directory is on sys.path so county_validator is importable
scraper_dir = Path(__file__).parent.parent
if str(scraper_dir) not in sys.path:
    sys.path.insert(0, str(scraper_dir))

# Load .env from scraper directory if present
try:
    from dotenv import load_dotenv
    env_file = scraper_dir / ".env"
    if env_file.exists():
        load_dotenv(str(env_file))
except ImportError:
    pass

import uvicorn

if __name__ == "__main__":
    port = int(os.getenv("RAG_PORT", "8001"))
    print(f"Starting RAG service on http://0.0.0.0:{port}")
    uvicorn.run(
        "rag_service.app:app",
        host="0.0.0.0",
        port=port,
        reload=False,
        log_level="info",
    )

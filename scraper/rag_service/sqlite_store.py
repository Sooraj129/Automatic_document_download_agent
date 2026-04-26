"""
sqlite_store.py — SQLite-based document index with FTS5 full-text search.

Replaces the flat JSON search-index.json for faster, scalable search.
Database file: cache/documents.db

Provides:
    upsert_document(doc: dict)  — insert or update a single document row
    search_fulltext(query: str) -> list[dict]
    search_by_account(account: str) -> list[dict]
    search_by_owner(name: str) -> list[dict]
    get_all_documents() -> list[dict]
    import_from_json(json_path: str) — one-time migration from search-index.json
"""
from __future__ import annotations

import json
import os
import sqlite3
from pathlib import Path
from typing import List

CACHE_DIR = Path(os.getenv("BASE_PATH", r"F:\DownloadPropertyAgent\downloads")).parent / "cache"
DB_PATH = CACHE_DIR / "documents.db"

_conn: sqlite3.Connection | None = None


def _get_conn() -> sqlite3.Connection:
    """Return a singleton database connection, creating tables on first call."""
    global _conn
    if _conn is not None:
        return _conn

    CACHE_DIR.mkdir(parents=True, exist_ok=True)
    _conn = sqlite3.connect(str(DB_PATH), check_same_thread=False)
    _conn.row_factory = sqlite3.Row
    _conn.execute("PRAGMA journal_mode=WAL")
    _conn.execute("PRAGMA foreign_keys=ON")

    _conn.executescript("""
        CREATE TABLE IF NOT EXISTS documents (
            id            INTEGER PRIMARY KEY AUTOINCREMENT,
            file_path     TEXT NOT NULL,
            file_name     TEXT NOT NULL,
            county        TEXT NOT NULL DEFAULT '',
            date_folder   TEXT NOT NULL DEFAULT '',
            account_number TEXT NOT NULL DEFAULT '',
            owner_name    TEXT NOT NULL DEFAULT '',
            parcel_id     TEXT NOT NULL DEFAULT '',
            excerpt       TEXT NOT NULL DEFAULT '',
            page_number   INTEGER,
            relative_path TEXT NOT NULL DEFAULT '',
            modified_at   TEXT NOT NULL DEFAULT '',
            UNIQUE(file_path, page_number)
        );

        CREATE VIRTUAL TABLE IF NOT EXISTS documents_fts USING fts5(
            file_name,
            county,
            account_number,
            owner_name,
            parcel_id,
            excerpt,
            content='documents',
            content_rowid='id'
        );

        -- Triggers to keep FTS in sync
        CREATE TRIGGER IF NOT EXISTS documents_ai AFTER INSERT ON documents BEGIN
            INSERT INTO documents_fts(rowid, file_name, county, account_number, owner_name, parcel_id, excerpt)
            VALUES (new.id, new.file_name, new.county, new.account_number, new.owner_name, new.parcel_id, new.excerpt);
        END;

        CREATE TRIGGER IF NOT EXISTS documents_ad AFTER DELETE ON documents BEGIN
            INSERT INTO documents_fts(documents_fts, rowid, file_name, county, account_number, owner_name, parcel_id, excerpt)
            VALUES ('delete', old.id, old.file_name, old.county, old.account_number, old.owner_name, old.parcel_id, old.excerpt);
        END;

        CREATE TRIGGER IF NOT EXISTS documents_au AFTER UPDATE ON documents BEGIN
            INSERT INTO documents_fts(documents_fts, rowid, file_name, county, account_number, owner_name, parcel_id, excerpt)
            VALUES ('delete', old.id, old.file_name, old.county, old.account_number, old.owner_name, old.parcel_id, old.excerpt);
            INSERT INTO documents_fts(rowid, file_name, county, account_number, owner_name, parcel_id, excerpt)
            VALUES (new.id, new.file_name, new.county, new.account_number, new.owner_name, new.parcel_id, new.excerpt);
        END;
    """)
    _conn.commit()
    return _conn


def _row_to_dict(row: sqlite3.Row) -> dict:
    """Convert a sqlite3.Row to the same dict shape as search-index.json entries."""
    return {
        "filePath": row["file_path"],
        "fileName": row["file_name"],
        "county": row["county"],
        "date": row["date_folder"],
        "accountNumber": row["account_number"],
        "ownerName": row["owner_name"],
        "parcelId": row["parcel_id"],
        "excerpt": row["excerpt"],
        "page_number": row["page_number"],
        "relativePath": row["relative_path"],
        "modifiedAt": row["modified_at"],
    }


def upsert_document(doc: dict) -> None:
    """Insert or update a single document entry."""
    conn = _get_conn()
    conn.execute(
        """INSERT INTO documents
           (file_path, file_name, county, date_folder, account_number,
            owner_name, parcel_id, excerpt, page_number, relative_path, modified_at)
           VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?, ?)
           ON CONFLICT(file_path, page_number) DO UPDATE SET
              file_name=excluded.file_name,
              county=excluded.county,
              date_folder=excluded.date_folder,
              account_number=excluded.account_number,
              owner_name=excluded.owner_name,
              parcel_id=excluded.parcel_id,
              excerpt=excluded.excerpt,
              relative_path=excluded.relative_path,
              modified_at=excluded.modified_at
        """,
        (
            doc.get("filePath", doc.get("file_path", "")),
            doc.get("fileName", doc.get("file_name", "")),
            doc.get("county", ""),
            doc.get("date", doc.get("date_folder", "")),
            doc.get("accountNumber", doc.get("account_number", "")),
            doc.get("ownerName", doc.get("owner_name", "")),
            doc.get("parcelId", doc.get("parcel_id", "")),
            doc.get("excerpt", ""),
            doc.get("page_number"),
            doc.get("relativePath", doc.get("relative_path", "")),
            doc.get("modifiedAt", doc.get("modified_at", "")),
        ),
    )
    conn.commit()


def search_fulltext(query: str, limit: int = 50) -> List[dict]:
    """FTS5 full-text search across all indexed fields."""
    conn = _get_conn()
    # Escape special FTS5 characters
    safe_query = query.replace('"', '""')
    try:
        rows = conn.execute(
            """SELECT d.* FROM documents d
               JOIN documents_fts fts ON d.id = fts.rowid
               WHERE documents_fts MATCH ?
               ORDER BY rank
               LIMIT ?""",
            (f'"{safe_query}"', limit),
        ).fetchall()
    except sqlite3.OperationalError:
        # Fallback to LIKE-based search if FTS match fails
        needle = f"%{query}%"
        rows = conn.execute(
            """SELECT * FROM documents
               WHERE file_name LIKE ? OR county LIKE ? OR account_number LIKE ?
                  OR owner_name LIKE ? OR parcel_id LIKE ? OR excerpt LIKE ?
               LIMIT ?""",
            (needle, needle, needle, needle, needle, needle, limit),
        ).fetchall()
    return [_row_to_dict(r) for r in rows]


def search_by_account(account: str) -> List[dict]:
    """Exact (case-insensitive) match on account_number."""
    conn = _get_conn()
    rows = conn.execute(
        "SELECT * FROM documents WHERE LOWER(account_number) = LOWER(?)",
        (account.strip(),),
    ).fetchall()
    return [_row_to_dict(r) for r in rows]


def search_by_owner(name: str, limit: int = 50) -> List[dict]:
    """LIKE-based owner name search (case-insensitive)."""
    conn = _get_conn()
    rows = conn.execute(
        "SELECT * FROM documents WHERE LOWER(owner_name) LIKE LOWER(?) LIMIT ?",
        (f"%{name.strip()}%", limit),
    ).fetchall()
    return [_row_to_dict(r) for r in rows]


def get_all_documents() -> List[dict]:
    """Return all indexed documents."""
    conn = _get_conn()
    rows = conn.execute("SELECT * FROM documents ORDER BY id DESC").fetchall()
    return [_row_to_dict(r) for r in rows]


def get_document_count() -> int:
    """Return total number of indexed documents."""
    conn = _get_conn()
    return conn.execute("SELECT COUNT(*) FROM documents").fetchone()[0]


def import_from_json(json_path: str | None = None) -> int:
    """
    One-time migration: read search-index.json and insert all entries into SQLite.
    Returns the number of rows imported.
    """
    if json_path is None:
        json_path = str(CACHE_DIR / "search-index.json")

    path = Path(json_path)
    if not path.exists():
        return 0

    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, list):
        return 0

    count = 0
    for doc in data:
        try:
            upsert_document(doc)
            count += 1
        except Exception:
            continue
    return count

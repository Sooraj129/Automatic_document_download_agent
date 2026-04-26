import React, { useState } from "react";
import { downloadDocument, hybridSearchApi, searchDocuments, viewRagPdf, downloadRagPdf } from "../api";
import { HybridSearchType, SearchHit } from "../types";
import { Skeleton } from "../components/Skeleton";

const SEARCH_TYPES: { value: HybridSearchType; label: string; hint?: string }[] = [
  { value: "fulltext", label: "Full-text", hint: "Keyword search across all fields" },
  { value: "account", label: "Account #", hint: "Exact account number match" },
  { value: "owner", label: "Owner Name", hint: "Fuzzy owner name matching" },
  { value: "semantic", label: "Semantic", hint: "AI vector similarity (requires RAG service)" },
];

export const SearchPage: React.FC = () => {
  const [value, setValue] = useState("");
  const [searchType, setSearchType] = useState<HybridSearchType>("fulltext");
  const [hits, setHits] = useState<SearchHit[]>([]);
  const [query, setQuery] = useState("");
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const run = async () => {
    const q = value.trim();
    if (!q) return;
    setBusy(true);
    setError(null);
    try {
      let resultHits: SearchHit[];
      let resultQuery: string;

      if (searchType === "fulltext") {
        const res = await searchDocuments(q);
        resultHits = res.hits;
        resultQuery = res.query;
      } else {
        const res = await hybridSearchApi(q, searchType);
        resultHits = res.hits;
        resultQuery = res.query;
      }

      setHits(resultHits);
      setQuery(resultQuery);
    } catch (err) {
      const msg = (err as Error).message;
      setError(
        searchType === "semantic"
          ? `Semantic search requires the RAG service on port 8001. (${msg})`
          : msg
      );
      setHits([]);
    } finally {
      setBusy(false);
    }
  };

  const onView = async (h: SearchHit) => {
    try {
      await viewRagPdf(h.filePath);
    } catch (err) {
      setError("Failed to open PDF: " + (err as Error).message);
    }
  };

  const onDownload = async (h: SearchHit) => {
    try {
      if (h.relativePath) {
        await downloadDocument(h.relativePath, h.fileName);
      } else {
        await downloadRagPdf(h.filePath, h.fileName);
      }
    } catch (err) {
      setError("Failed to download: " + (err as Error).message);
    }
  };

  return (
    <div className="page">
      <div className="page-header">
        <h1>🔍 Search Documents</h1>
      </div>

      <div className="search-bar">
        <input
          placeholder={
            searchType === "account"
              ? "Enter account number…"
              : searchType === "owner"
              ? "Enter owner name…"
              : searchType === "semantic"
              ? "Describe what you're looking for…"
              : "Account number, parcel ID, owner name, or keyword…"
          }
          value={value}
          onChange={(e) => setValue(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && run()}
        />
        <select
          value={searchType}
          onChange={(e) => setSearchType(e.target.value as HybridSearchType)}
          style={{ marginLeft: "0.5rem" }}
        >
          {SEARCH_TYPES.map((t) => (
            <option key={t.value} value={t.value} title={t.hint}>
              {t.label}
            </option>
          ))}
        </select>
        <button onClick={run} disabled={busy || !value.trim()}>
          {busy ? "Searching…" : "Search"}
        </button>
      </div>

      {error && <div className="page-error">{error}</div>}

      {query && (
        <div className="muted" style={{ marginBottom: "0.5rem" }}>
          {hits.length} result(s) for &ldquo;{query}&rdquo;{" "}
          <span style={{ opacity: 0.6 }}>
            [{SEARCH_TYPES.find((t) => t.value === searchType)?.label}]
          </span>
        </div>
      )}

      <div className="search-results-grid">
        {busy &&
          Array.from({ length: 6 }).map((_, i) => (
            <div key={`sk-${i}`} className="search-result-card" style={{ display: "grid", gap: 8 }}>
              <Skeleton height={16} width="60%" />
              <Skeleton height={12} width="40%" />
              <Skeleton height={12} width="80%" />
              <Skeleton height={28} width={120} />
            </div>
          ))}
        {!busy && hits.map((h, idx) => (
          <div key={`${h.filePath}-${idx}`} className="search-result-card">
            <div className="search-result-name">{h.fileName}</div>
            <div className="search-result-tags">
              {h.county && <span className="source-tag">{h.county}</span>}
              {h.page_number != null && <span className="source-tag">pg {h.page_number}</span>}
              {h.similarity_score != null && (
                <span className="source-tag source-tag--score">
                  {Math.round(h.similarity_score * 100)}%
                </span>
              )}
            </div>
            <div className="search-result-details">
              {h.ownerName && (
                <div><span className="detail-label">Owner</span> {h.ownerName}</div>
              )}
              {h.accountNumber && (
                <div><span className="detail-label">Account</span> {h.accountNumber}</div>
              )}
              {h.parcelId && (
                <div><span className="detail-label">Parcel</span> {h.parcelId}</div>
              )}
            </div>
            {h.excerpt && (
              <div className="search-result-excerpt">{h.excerpt.slice(0, 200)}</div>
            )}
            <div className="search-result-actions">
              <button className="source-btn source-btn--view" onClick={() => onView(h)}>
                👁 View
              </button>
              <button className="source-btn source-btn--dl" onClick={() => onDownload(h)}>
                ⬇ Download
              </button>
            </div>
          </div>
        ))}
        {query && hits.length === 0 && !busy && (
          <div className="muted" style={{ gridColumn: "1 / -1" }}>No documents matched.</div>
        )}
      </div>
    </div>
  );
};

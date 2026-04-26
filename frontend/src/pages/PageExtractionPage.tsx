import React, { useState } from "react";
import { downloadExtractedPage, extractPageApi } from "../api";
import { PageExtractionResult } from "../types";

export const PageExtractionPage: React.FC = () => {
  const [account, setAccount] = useState("");
  const [result, setResult] = useState<PageExtractionResult | null>(null);
  const [busy, setBusy] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const extract = async () => {
    const q = account.trim();
    if (!q) return;
    setBusy(true);
    setError(null);
    setResult(null);
    try {
      const r = await extractPageApi(q);
      setResult(r);
    } catch (err) {
      const msg = (err as Error).message;
      setError(
        msg.includes("404")
          ? `No document found containing account "${q}".`
          : msg.includes("503") || msg.includes("Network")
          ? "RAG service is not running. Start it with: cd scraper && python -m rag_service.start"
          : msg
      );
    } finally {
      setBusy(false);
    }
  };

  const onDownload = async () => {
    if (!result) return;
    const fileName = `account_${result.account}_page_${result.page_number}.pdf`;
    try {
      await downloadExtractedPage(result.account, fileName);
    } catch (err) {
      setError((err as Error).message);
    }
  };

  return (
    <div className="page">
      <div className="page-header">
        <h1>Page Extraction</h1>
      </div>
      <p className="muted">
        Enter an account number to find and extract the exact PDF page that
        contains it from the downloaded documents.
      </p>

      <div className="search-bar">
        <input
          placeholder="Account number (e.g. 0661870000001)"
          value={account}
          onChange={(e) => setAccount(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && extract()}
        />
        <button onClick={extract} disabled={busy || !account.trim()}>
          {busy ? "Extracting…" : "Extract Page"}
        </button>
      </div>

      {error && <div className="page-error">{error}</div>}

      {result && (
        <div
          className="hit-card"
          style={{ maxWidth: 520, marginTop: "1.5rem" }}
        >
          <div className="hit-header">
            <span className="hit-file mono">{result.source_file}</span>
            <span className="badge badge--idle">Extracted</span>
          </div>
          <div className="hit-row">
            <span className="hit-label">Account</span>
            <code>{result.account}</code>
          </div>
          <div className="hit-row">
            <span className="hit-label">Page Number</span>
            <span>{result.page_number}</span>
          </div>
          <div className="hit-row">
            <span className="hit-label">Output File</span>
            <span className="mono" style={{ fontSize: "0.8rem" }}>
              {result.relative_output}
            </span>
          </div>
          <button
            className="hit-download"
            onClick={onDownload}
            style={{ marginTop: "0.75rem" }}
          >
            Download Extracted Page PDF
          </button>
        </div>
      )}
    </div>
  );
};

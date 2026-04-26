/**
 * ragService.ts — Feature 14, 15, 17, 19
 *
 * HTTP client for the Python RAG microservice (port 8001).
 * Uses Node 18+ native fetch — no extra dependencies needed.
 *
 * All functions are resilient: if the RAG service is down they either
 * throw (callers handle it) or return false (isRagServiceHealthy).
 */

import { AppSettings } from "../config/AppSettings";
import {
  RagResponse,
  PageExtractionResult,
  HybridSearchType,
  HybridSearchResponse,
  CountyValidationResult,
  RagSearchResponse,
} from "../types";

const RAG_BASE = AppSettings.ragServiceUrl; // http://localhost:8001

/** Internal fetch wrapper — throws on non-OK responses with the body text. */
async function ragFetch<T>(path: string, options?: RequestInit): Promise<T> {
  const url = `${RAG_BASE}${path}`;
  const res = await fetch(url, {
    ...options,
    headers: {
      "Content-Type": "application/json",
      ...(options?.headers ?? {}),
    },
  });
  if (!res.ok) {
    const body = await res.text();
    throw new Error(`RAG service ${res.status}: ${body}`);
  }
  return res.json() as Promise<T>;
}

/** Check whether the Python RAG service is reachable. Never throws. */
export async function isRagServiceHealthy(): Promise<boolean> {
  try {
    const res = await fetch(`${RAG_BASE}/health`, {
      signal: AbortSignal.timeout(3000),
    });
    return res.ok;
  } catch {
    return false;
  }
}

/** Feature 14: Submit a natural-language query through the RAG pipeline. */
export async function ragQuery(
  query: string,
  county?: string,
  accountNumber?: string,
  model?: string
): Promise<RagResponse> {
  return ragFetch<RagResponse>("/rag/query", {
    method: "POST",
    body: JSON.stringify({ query, county, account_number: accountNumber, model }),
  });
}

/** Feature 15: Find and extract the page containing an account number. */
export async function extractPage(account: string): Promise<PageExtractionResult> {
  return ragFetch<PageExtractionResult>(
    `/extract-page?account=${encodeURIComponent(account)}`
  );
}

/** Stream the extracted-page PDF for an account. */
export async function streamExtractedPage(
  account: string
): Promise<{ body: ReadableStream<Uint8Array>; fileName: string }> {
  const url = `${RAG_BASE}/extract-page/download?account=${encodeURIComponent(account)}`;
  const res = await fetch(url);
  if (!res.ok) {
    const body = await res.text();
    throw new Error(`RAG ${res.status}: ${body}`);
  }
  if (!res.body) throw new Error("extract-page download returned no body");
  const disposition = res.headers.get("content-disposition") ?? "";
  const match = disposition.match(/filename="?([^"]+)"?/i);
  const fileName = match?.[1] ?? `account_${account}.pdf`;
  return { body: res.body, fileName };
}

/** Feature 17: Hybrid search across account / owner / fulltext / semantic modes. */
export async function hybridSearch(
  query: string,
  type: HybridSearchType = "fulltext",
  county?: string
): Promise<HybridSearchResponse> {
  const params = new URLSearchParams({ q: query, type });
  if (county) params.set("county", county);
  return ragFetch<HybridSearchResponse>(`/search/hybrid?${params}`);
}

/** Feature 11: Validate all county websites and return their access status. */
export async function validateCounties(): Promise<CountyValidationResult[]> {
  return ragFetch<CountyValidationResult[]>("/county/validate");
}

/** Feature 13: Index a newly downloaded PDF into the FAISS vector store. */
export async function indexDocument(
  filePath: string,
  county: string
): Promise<void> {
  await ragFetch<unknown>("/index-document", {
    method: "POST",
    body: JSON.stringify({ file_path: filePath, county }),
  });
}

/** RAG search — synthesized answer + matching documents. */
export async function ragSearch(
  query: string,
  topK?: number,
  model?: string
): Promise<RagSearchResponse> {
  return ragFetch<RagSearchResponse>("/search", {
    method: "POST",
    body: JSON.stringify({ query, top_k: topK ?? 5, model }),
  });
}

/** Stream a PDF from the Python /download endpoint. */
export async function streamPdf(
  filePath: string
): Promise<{ body: ReadableStream<Uint8Array>; fileName: string }> {
  const url = `${RAG_BASE}/download?file=${encodeURIComponent(filePath)}`;
  const res = await fetch(url);
  if (!res.ok) {
    const body = await res.text();
    throw new Error(`RAG download ${res.status}: ${body}`);
  }
  if (!res.body) {
    throw new Error("RAG download returned no body");
  }
  const fileName =
    filePath.replace(/\\/g, "/").split("/").pop() || "document.pdf";
  return { body: res.body, fileName };
}

/** Trigger a full re-ingest of BASE_PATH on the Python side. */
export async function ingestAll(): Promise<{
  indexed_files: number;
  indexed_chunks: number;
  skipped_files: number;
  errors: { file: string; error: string }[];
}> {
  return ragFetch("/ingest", { method: "POST" });
}

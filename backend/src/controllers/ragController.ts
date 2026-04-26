/**
 * ragController.ts — Features 14, 15, 17, 11
 *
 * Request handlers for the RAG-related endpoints:
 *   GET  /extract-page?account=...
 *   POST /rag/query
 *   GET  /county/validate
 *   GET  /search/hybrid?q=...&type=...
 */

import { Request, Response } from "express";
import { Readable } from "stream";
import {
  extractPage,
  validateCounties,
  hybridSearch,
  ragQuery,
  ragSearch,
  streamPdf,
  streamExtractedPage,
  ingestAll,
} from "../services/ragService";
import { HybridSearchType } from "../types";

/** Feature 15: Extract the page containing an account number. */
export async function handleExtractPage(
  req: Request,
  res: Response
): Promise<void> {
  const account = String(req.query.account ?? "").trim();
  if (!account) {
    res.status(400).json({ error: "account query param is required" });
    return;
  }
  try {
    const result = await extractPage(account);
    res.json(result);
  } catch (err) {
    const msg = (err as Error).message;
    const status = msg.includes("404") ? 404 : 503;
    res.status(status).json({ error: msg });
  }
}

/** Feature 14: RAG chatbot query — returns structured JSON response. */
export async function handleRagQuery(
  req: Request,
  res: Response
): Promise<void> {
  const { query, county, account_number } = req.body as {
    query?: string;
    county?: string;
    account_number?: string;
  };
  if (!query) {
    res.status(400).json({ error: "query is required" });
    return;
  }
  try {
    const result = await ragQuery(query, county, account_number);
    res.json(result);
  } catch (err) {
    res.status(503).json({ error: (err as Error).message });
  }
}

/** Feature 11: Return validation status for all county websites. */
export async function handleCountyValidate(
  _req: Request,
  res: Response
): Promise<void> {
  try {
    const results = await validateCounties();
    res.json(results);
  } catch (err) {
    res
      .status(503)
      .json({ error: "RAG service unavailable: " + (err as Error).message });
  }
}

/** Feature 17: Hybrid search across account / owner / fulltext / semantic modes. */
export async function handleHybridSearch(
  req: Request,
  res: Response
): Promise<void> {
  const q = String(req.query.q ?? "").trim();
  const type = String(req.query.type ?? "fulltext") as HybridSearchType;
  const county = req.query.county ? String(req.query.county) : undefined;

  if (!q) {
    res.status(400).json({ error: "q (query) parameter is required" });
    return;
  }

  const validTypes: HybridSearchType[] = [
    "account",
    "owner",
    "fulltext",
    "semantic",
  ];
  if (!validTypes.includes(type)) {
    res
      .status(400)
      .json({ error: `type must be one of: ${validTypes.join(", ")}` });
    return;
  }

  try {
    const result = await hybridSearch(q, type, county);
    res.json(result);
  } catch (err) {
    res.status(503).json({ error: (err as Error).message });
  }
}

/** POST /api/search — RAG answer + matching documents. */
export async function handleRagSearch(
  req: Request,
  res: Response
): Promise<void> {
  const { query, top_k, model } = (req.body ?? {}) as { query?: string; top_k?: number; model?: string };
  if (!query || !String(query).trim()) {
    res.status(400).json({ error: "query is required" });
    return;
  }
  try {
    const result = await ragSearch(String(query).trim(), top_k, model);
    res.json(result);
  } catch (err) {
    res.status(503).json({ error: (err as Error).message });
  }
}

/** GET /api/rag/download — stream a PDF served by the Python service. */
export async function handleRagDownload(
  req: Request,
  res: Response
): Promise<void> {
  const file = String(req.query.file ?? "").trim();
  if (!file) {
    res.status(400).json({ error: "file query param is required" });
    return;
  }
  try {
    const { body, fileName } = await streamPdf(file);
    res.setHeader("Content-Type", "application/pdf");
    res.setHeader(
      "Content-Disposition",
      `inline; filename="${fileName.replace(/"/g, "")}"`
    );
    // Convert Web ReadableStream -> Node Readable and pipe.
    Readable.fromWeb(body as unknown as import("stream/web").ReadableStream)
      .pipe(res);
  } catch (err) {
    const msg = (err as Error).message;
    const status = msg.includes("404") ? 404 : 503;
    res.status(status).json({ error: msg });
  }
}

/** GET /api/extract-page/download — stream extracted single-page PDF. */
export async function handleExtractPageDownload(
  req: Request,
  res: Response
): Promise<void> {
  const account = String(req.query.account ?? "").trim();
  if (!account) {
    res.status(400).json({ error: "account query param is required" });
    return;
  }
  try {
    const { body, fileName } = await streamExtractedPage(account);
    res.setHeader("Content-Type", "application/pdf");
    res.setHeader(
      "Content-Disposition",
      `attachment; filename="${fileName.replace(/"/g, "")}"`
    );
    Readable.fromWeb(body as unknown as import("stream/web").ReadableStream)
      .pipe(res);
  } catch (err) {
    const msg = (err as Error).message;
    const status = msg.includes("404") ? 404 : 503;
    res.status(status).json({ error: msg });
  }
}

/** POST /api/rag/ingest — trigger a full re-ingest on the Python side. */
export async function handleRagIngest(
  _req: Request,
  res: Response
): Promise<void> {
  try {
    const result = await ingestAll();
    res.json(result);
  } catch (err) {
    res.status(503).json({ error: (err as Error).message });
  }
}

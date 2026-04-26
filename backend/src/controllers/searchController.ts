import fs from "fs";
import path from "path";
import { Request, Response } from "express";
import { resolveDownloadPath, search } from "../services/searchService";

export async function handleSearch(req: Request, res: Response): Promise<void> {
  const query = String(req.query.q ?? req.query.query ?? "").trim();
  if (!query) {
    res.status(400).json({ error: "query (q) is required" });
    return;
  }
  const hits = await search(query);
  res.json({ query, count: hits.length, hits });
}

export function handleDownload(req: Request, res: Response): void {
  const rel = String(req.query.path ?? "");
  if (!rel) {
    res.status(400).json({ error: "path is required" });
    return;
  }
  try {
    const full = resolveDownloadPath(rel);
    res.setHeader("Content-Type", "application/pdf");
    res.setHeader(
      "Content-Disposition",
      `attachment; filename="${path.basename(full)}"`
    );
    fs.createReadStream(full).pipe(res);
  } catch (err) {
    res.status(404).json({ error: (err as Error).message });
  }
}

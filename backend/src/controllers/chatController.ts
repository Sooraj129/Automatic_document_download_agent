import { Request, Response } from "express";
import { answer } from "../services/chatService";

export async function handleQuery(req: Request, res: Response): Promise<void> {
  const { query, model } = req.body as { query?: string; model?: string };
  const trimmed = String(query ?? "").trim();
  if (!trimmed) {
    res.status(400).json({ error: "query is required" });
    return;
  }
  const result = await answer(trimmed, model);
  res.json({
    query: trimmed,
    answer: result.text,
    structured: result.structured ?? null,
  });
}

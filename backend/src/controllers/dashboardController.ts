import { Request, Response } from "express";
import { getDashboardStats, getRecentFiles } from "../services/statsService";
import { getAllJobStates } from "../services/jobService";

export function handleStats(_req: Request, res: Response): void {
  const stats = getDashboardStats();
  const jobs = getAllJobStates();
  res.json({ ...stats, jobs });
}

export function handleRecent(req: Request, res: Response): void {
  const limit = Math.min(Number(req.query.limit ?? 20) || 20, 10000);
  res.json(getRecentFiles(limit));
}

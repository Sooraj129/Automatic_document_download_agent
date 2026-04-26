import { Request, Response } from "express";
import {
  addCounty,
  readCounties,
  removeCounty,
  updateCounty,
} from "../services/countyService";
import {
  getJobState,
  recordReport,
  runScraperOnce,
  startCounty,
  stopCounty,
} from "../services/jobService";
import { getCountyStats } from "../services/statsService";
import { CountyConfig, ScrapeRunReport } from "../types";

export function handleList(_req: Request, res: Response): void {
  const counties = readCounties().map((c) => ({
    ...c,
    job: getJobState(c.name),
    stats: getCountyStats(c.name),
  }));
  res.json(counties);
}

export function handleAdd(req: Request, res: Response): void {
  const { name, scraper, schedule, enabled } = req.body as Partial<CountyConfig>;
  if (!name || !scraper || !schedule) {
    res.status(400).json({ error: "name, scraper, and schedule are required" });
    return;
  }
  try {
    const created = addCounty({
      name,
      scraper,
      schedule,
      enabled: enabled ?? true,
    });
    res.status(201).json(created);
  } catch (err) {
    res.status(400).json({ error: (err as Error).message });
  }
}

export function handleUpdate(req: Request, res: Response): void {
  const { name } = req.params;
  try {
    const updated = updateCounty(name, req.body ?? {});
    res.json(updated);
  } catch (err) {
    res.status(404).json({ error: (err as Error).message });
  }
}

export function handleRemove(req: Request, res: Response): void {
  const { name } = req.params;
  try {
    stopCounty(name);
  } catch {
    /* not running — ignore */
  }
  removeCounty(name);
  res.status(204).end();
}

export function handleStart(req: Request, res: Response): void {
  const { name } = req.body as { name?: string };
  if (!name) {
    res.status(400).json({ error: "name is required" });
    return;
  }
  try {
    const state = startCounty(name);
    res.json(state);
  } catch (err) {
    res.status(400).json({ error: (err as Error).message });
  }
}

export function handleStop(req: Request, res: Response): void {
  const { name } = req.body as { name?: string };
  if (!name) {
    res.status(400).json({ error: "name is required" });
    return;
  }
  try {
    const state = stopCounty(name);
    res.json(state);
  } catch (err) {
    res.status(400).json({ error: (err as Error).message });
  }
}

export function handleRunNow(req: Request, res: Response): void {
  const { name } = req.body as { name?: string };
  if (!name) {
    res.status(400).json({ error: "name is required" });
    return;
  }
  try {
    runScraperOnce(name);
    res.json(getJobState(name));
  } catch (err) {
    res.status(400).json({ error: (err as Error).message });
  }
}

export function handleReport(req: Request, res: Response): void {
  const { county, newFiles, failed, timestamp } =
    req.body as Partial<ScrapeRunReport>;
  if (!county || newFiles === undefined || failed === undefined) {
    res.status(400).json({ error: "county, newFiles, failed required" });
    return;
  }
  recordReport({
    county,
    newFiles,
    failed,
    timestamp: timestamp ?? new Date().toISOString(),
  });
  res.status(202).json({ ok: true });
}

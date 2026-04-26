import fs from "fs";
import path from "path";
import { AppSettings } from "../config/AppSettings";
import { CountyStats, DashboardStats } from "../types";

function listCountyDirs(): string[] {
  if (!fs.existsSync(AppSettings.basePath)) return [];
  return fs
    .readdirSync(AppSettings.basePath, { withFileTypes: true })
    .filter((e) => e.isDirectory())
    .map((e) => e.name);
}

function listDateDirs(countyDir: string): string[] {
  return fs
    .readdirSync(countyDir, { withFileTypes: true })
    .filter((e) => e.isDirectory())
    .map((e) => e.name);
}

function listFiles(dir: string): string[] {
  return fs
    .readdirSync(dir, { withFileTypes: true })
    .filter((e) => e.isFile())
    .map((e) => e.name);
}

function ensureBase(): void {
  fs.mkdirSync(AppSettings.basePath, { recursive: true });
}

export function getCountyStats(county: string): CountyStats {
  ensureBase();
  const countyDir = path.join(AppSettings.basePath, county);

  const stat: CountyStats = {
    county,
    total: 0,
    byDate: {},
    lastFileAt: null,
  };

  if (!fs.existsSync(countyDir)) return stat;

  let lastMtime = 0;

  for (const date of listDateDirs(countyDir)) {
    const dateDir = path.join(countyDir, date);
    const files = listFiles(dateDir);
    stat.byDate[date] = files.length;
    stat.total += files.length;

    for (const f of files) {
      const m = fs.statSync(path.join(dateDir, f)).mtimeMs;
      if (m > lastMtime) lastMtime = m;
    }
  }

  stat.lastFileAt = lastMtime ? new Date(lastMtime).toISOString() : null;
  return stat;
}

export function getDashboardStats(): DashboardStats {
  ensureBase();
  const counties = listCountyDirs();
  const perCounty = counties.map(getCountyStats);
  const total = perCounty.reduce((acc, c) => acc + c.total, 0);

  const lastUpdated = perCounty
    .map((c) => c.lastFileAt)
    .filter((v): v is string => !!v)
    .sort()
    .pop() ?? null;

  return {
    total,
    counties: perCounty,
    lastUpdated,
    generatedAt: new Date().toISOString(),
  };
}

export function getRecentFiles(limit = 20): Array<{
  county: string;
  date: string;
  fileName: string;
  filePath: string;
  modifiedAt: string;
}> {
  ensureBase();
  const items: Array<{
    county: string;
    date: string;
    fileName: string;
    filePath: string;
    modifiedAt: string;
    mtimeMs: number;
  }> = [];

  for (const county of listCountyDirs()) {
    const countyDir = path.join(AppSettings.basePath, county);
    for (const date of listDateDirs(countyDir)) {
      const dateDir = path.join(countyDir, date);
      for (const f of listFiles(dateDir)) {
        const fp = path.join(dateDir, f);
        const m = fs.statSync(fp).mtimeMs;
        items.push({
          county,
          date,
          fileName: f,
          filePath: fp,
          modifiedAt: new Date(m).toISOString(),
          mtimeMs: m,
        });
      }
    }
  }

  return items
    .sort((a, b) => b.mtimeMs - a.mtimeMs)
    .slice(0, limit)
    .map(({ mtimeMs: _m, ...rest }) => rest);
}

export function countFilesAddedSince(sinceMs: number): number {
  ensureBase();
  let count = 0;
  for (const county of listCountyDirs()) {
    const countyDir = path.join(AppSettings.basePath, county);
    for (const date of listDateDirs(countyDir)) {
      const dateDir = path.join(countyDir, date);
      for (const f of listFiles(dateDir)) {
        if (fs.statSync(path.join(dateDir, f)).mtimeMs >= sinceMs) count++;
      }
    }
  }
  return count;
}


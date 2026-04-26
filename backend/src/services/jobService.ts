import fs from "fs";
import path from "path";
import { spawn, ChildProcess } from "child_process";
import cron, { ScheduledTask } from "node-cron";
import { AppSettings } from "../config/AppSettings";
import { JobState, ScrapeRunReport } from "../types";
import { findCounty, readCounties } from "./countyService";

interface JobEntry {
  state: JobState;
  task?: ScheduledTask;
  process?: ChildProcess;
}

const jobs = new Map<string, JobEntry>();

function getOrInit(county: string): JobEntry {
  let entry = jobs.get(county);
  if (!entry) {
    entry = { state: { county, status: "idle" } };
    jobs.set(county, entry);
  }
  return entry;
}

function appendLog(county: string, line: string): void {
  fs.mkdirSync(AppSettings.logsDir, { recursive: true });
  const file = path.join(AppSettings.logsDir, `${county}.log`);
  fs.appendFileSync(file, `[${new Date().toISOString()}] ${line}\n`);
}

export function runScraperOnce(county: string): void {
  const cfg = findCounty(county);
  if (!cfg) throw new Error(`County '${county}' not found`);

  const entry = getOrInit(county);
  if (entry.state.status === "running") {
    appendLog(county, "Skip: previous run still in progress");
    return;
  }

  const scriptPath = path.join(AppSettings.scrapersDir, cfg.scraper);
  if (!fs.existsSync(scriptPath)) {
    appendLog(county, `Scraper script missing: ${scriptPath}`);
    entry.state.status = "idle";
    entry.state.lastError = `Scraper script missing: ${scriptPath}`;
    return;
  }

  entry.state.status = "running";
  entry.state.lastRunAt = new Date().toISOString();
  entry.state.lastError = undefined;

  appendLog(county, `Starting scraper: ${cfg.scraper}`);

  const child = spawn(AppSettings.pythonBin, [scriptPath], {
    cwd: AppSettings.scrapersDir,
    env: {
      ...process.env,
      COUNTY_NAME: cfg.name,
      BASE_PATH: AppSettings.basePath,
    },
  });

  entry.process = child;

  child.stdout.on("data", (b) => appendLog(county, `STDOUT ${b.toString().trim()}`));
  child.stderr.on("data", (b) => appendLog(county, `STDERR ${b.toString().trim()}`));

  child.on("close", (code) => {
    entry.state.status = "idle";
    entry.state.lastFinishedAt = new Date().toISOString();
    entry.process = undefined;
    appendLog(county, `Scraper exited with code ${code}`);
    if (code !== 0) entry.state.lastError = `Exit code ${code}`;
  });

  child.on("error", (err) => {
    entry.state.status = "idle";
    entry.state.lastError = err.message;
    entry.process = undefined;
    appendLog(county, `Spawn error: ${err.message}`);
  });
}

export function startCounty(county: string): JobState {
  const cfg = findCounty(county);
  if (!cfg) throw new Error(`County '${county}' not found`);

  const entry = getOrInit(county);

  if (entry.task) entry.task.stop();
  if (!cron.validate(cfg.schedule)) {
    throw new Error(`Invalid cron expression for '${county}': ${cfg.schedule}`);
  }

  entry.task = cron.schedule(cfg.schedule, () => runScraperOnce(county), {
    scheduled: true,
  });
  entry.state.status = entry.state.status === "running" ? "running" : "idle";
  appendLog(county, `Scheduled: ${cfg.schedule}`);
  return entry.state;
}

export function stopCounty(county: string): JobState {
  const entry = getOrInit(county);
  if (entry.task) {
    entry.task.stop();
    entry.task = undefined;
  }
  if (entry.process) {
    entry.process.kill();
    entry.process = undefined;
  }
  entry.state.status = "stopped";
  appendLog(county, "Stopped (schedule + process)");
  return entry.state;
}

export function getJobState(county: string): JobState {
  return getOrInit(county).state;
}

export function getAllJobStates(): JobState[] {
  // Make sure every configured county has an entry
  for (const c of readCounties()) getOrInit(c.name);
  return Array.from(jobs.values()).map((e) => e.state);
}

export function recordReport(report: ScrapeRunReport): void {
  const entry = getOrInit(report.county);
  entry.state.lastNewFiles = report.newFiles;
  entry.state.lastFailed = report.failed;
  entry.state.lastFinishedAt = report.timestamp;
  appendLog(
    report.county,
    `Report: new=${report.newFiles} failed=${report.failed}`
  );
}

export function bootstrapSchedules(): void {
  for (const c of readCounties()) {
    if (c.enabled) {
      try {
        startCounty(c.name);
      } catch (err) {
        appendLog(c.name, `Failed to start schedule: ${(err as Error).message}`);
      }
    }
  }
}

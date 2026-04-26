import fs from "fs";
import path from "path";
import { AppSettings } from "../config/AppSettings";
import { CountiesFile, CountyConfig } from "../types";

function ensureFile(): void {
  const dir = path.dirname(AppSettings.countiesConfig);
  fs.mkdirSync(dir, { recursive: true });
  if (!fs.existsSync(AppSettings.countiesConfig)) {
    fs.writeFileSync(
      AppSettings.countiesConfig,
      JSON.stringify({ counties: [] }, null, 2),
      "utf-8"
    );
  }
}

export function readCounties(): CountyConfig[] {
  ensureFile();
  const raw = fs.readFileSync(AppSettings.countiesConfig, "utf-8");
  const data = JSON.parse(raw) as CountiesFile;
  return Array.isArray(data.counties) ? data.counties : [];
}

export function writeCounties(counties: CountyConfig[]): void {
  ensureFile();
  const tmp = AppSettings.countiesConfig + ".tmp";
  fs.writeFileSync(tmp, JSON.stringify({ counties }, null, 2), "utf-8");
  fs.renameSync(tmp, AppSettings.countiesConfig);
}

export function findCounty(name: string): CountyConfig | undefined {
  return readCounties().find(
    (c) => c.name.toLowerCase() === name.toLowerCase()
  );
}

export function addCounty(input: CountyConfig): CountyConfig {
  const counties = readCounties();
  if (counties.some((c) => c.name.toLowerCase() === input.name.toLowerCase())) {
    throw new Error(`County '${input.name}' already exists`);
  }
  counties.push(input);
  writeCounties(counties);

  // Auto-create base county folder so the dashboard can show it immediately
  const countyDir = path.join(AppSettings.basePath, input.name);
  fs.mkdirSync(countyDir, { recursive: true });

  return input;
}

export function updateCounty(
  name: string,
  patch: Partial<CountyConfig>
): CountyConfig {
  const counties = readCounties();
  const idx = counties.findIndex(
    (c) => c.name.toLowerCase() === name.toLowerCase()
  );
  if (idx === -1) throw new Error(`County '${name}' not found`);
  counties[idx] = { ...counties[idx], ...patch, name: counties[idx].name };
  writeCounties(counties);
  return counties[idx];
}

export function removeCounty(name: string): void {
  const counties = readCounties().filter(
    (c) => c.name.toLowerCase() !== name.toLowerCase()
  );
  writeCounties(counties);
}

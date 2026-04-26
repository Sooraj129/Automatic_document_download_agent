import fs from "fs";
import path from "path";
import pdfParse from "pdf-parse";
import { AppSettings } from "../config/AppSettings";

export interface IndexEntry {
  filePath: string;
  county: string;
  date: string;
  fileName: string;
  mtimeMs: number;
  size: number;
  accountNumber: string;
  ownerName: string;
  parcelId: string;
  excerpt: string;
}

export interface SearchHit extends Omit<IndexEntry, "mtimeMs"> {
  relativePath: string;
  modifiedAt: string;
}

const CACHE_DIR = path.join(path.dirname(AppSettings.basePath), "cache");
const CACHE_FILE = path.join(CACHE_DIR, "search-index.json");

const cache = new Map<string, IndexEntry>();
let loaded = false;
let indexing: Promise<void> | null = null;

function loadCache(): void {
  if (loaded) return;
  loaded = true;
  try {
    if (fs.existsSync(CACHE_FILE)) {
      const raw = fs.readFileSync(CACHE_FILE, "utf-8");
      const arr = JSON.parse(raw) as IndexEntry[];
      for (const e of arr) cache.set(e.filePath, e);
    }
  } catch {
    cache.clear();
  }
}

function persist(): void {
  try {
    fs.mkdirSync(CACHE_DIR, { recursive: true });
    const tmp = CACHE_FILE + ".tmp";
    fs.writeFileSync(tmp, JSON.stringify(Array.from(cache.values()), null, 0));
    fs.renameSync(tmp, CACHE_FILE);
  } catch {
    /* cache is best-effort */
  }
}

function extractAccount(rawText: string, normalizedText: string): string {
  // 1) Label BEFORE the number: "Account #: 12345"
  const labelBefore = normalizedText.match(
    /account\s*(?:number|no\.?|#)?\s*[:\-]?\s*([A-Z0-9\-]{5,25})/i
  );
  if (labelBefore?.[1]) return labelBefore[1].trim();

  // 2) Label AFTER the number (HCAD/Dallas layouts put the account on the line
  //    before the "Account #:" label). Use raw text so newlines are intact.
  const labelAfter = rawText.match(
    /([A-Z0-9\-]{6,25})\s*\n\s*account\s*(?:number|no\.?|#)?\s*[:\-]?/i
  );
  if (labelAfter?.[1]) return labelAfter[1].trim();

  // 3) Bare 17-digit numeric — HCAD/Dallas account format.
  const bare17 = normalizedText.match(/\b(\d{17})\b/);
  if (bare17?.[1]) return bare17[1];

  // 4) "R" + 9 digits — common Texas format.
  const rFormat = normalizedText.match(/\b(R\d{9})\b/i);
  if (rFormat?.[1]) return rFormat[1].toUpperCase();

  return "";
}

function extractOwner(text: string, n: string): string {
  // Pattern A: Dallas/HCAD "Notice of Appraised Value" — owner is on the
  // line after an "Ownership:" header row. Operates on raw text (newlines kept).
  const headerRow = text.match(
    /Ownership:[^\n]*\n\s*([A-Z&][A-Z0-9\s,.&'\-]{2,}?)\s*(?:\n|$)/
  );
  if (headerRow?.[1]) return headerRow[1].trim();

  // Pattern B: ARB tabular "ACCOUNT YEAR NAME ADDRESS" — capture name after
  // the 17-digit account + 4-digit year.
  const tabular = text.match(
    /\b\d{15,20}\s+\d{4}\s+([A-Z][A-Z0-9\s,.&'\-]{4,}?)\s+\d/
  );
  if (tabular?.[1]) return tabular[1].trim();

  // Pattern C: fallback — explicit "Owner Name:" / "Property Owner:" label.
  const labelled = n.match(
    /(?:owner\s*name|property\s*owner)\s*[:\-]\s*([A-Z][A-Z\s,.&'\-]{2,}?)(?=\s{2,}|account|parcel|geo|panel|$)/i
  );
  return labelled?.[1]?.trim() ?? "";
}

function extractFields(text: string): Pick<IndexEntry, "accountNumber" | "ownerName" | "parcelId"> {
  const n = text.replace(/\s+/g, " ").replace(/\u00a0/g, " ");
  const accountNumber = extractAccount(text, n);
  const ownerName = extractOwner(text, n);
  const parcel = n.match(
    /(?:parcel\s*id|geo(?:graphic)?\s*id)\s*[:\-]?\s*([A-Z0-9\s\-\/]+?)(?=\s{2,}|account|owner|$)/i
  );
  return {
    accountNumber,
    ownerName,
    parcelId: parcel?.[1]?.trim() ?? "",
  };
}

function walkPdfs(): string[] {
  const base = AppSettings.basePath;
  if (!fs.existsSync(base)) return [];
  const found: string[] = [];
  for (const county of fs.readdirSync(base)) {
    const cdir = path.join(base, county);
    if (!fs.statSync(cdir).isDirectory()) continue;
    for (const date of fs.readdirSync(cdir)) {
      const ddir = path.join(cdir, date);
      if (!fs.statSync(ddir).isDirectory()) continue;
      for (const f of fs.readdirSync(ddir)) {
        if (f.toLowerCase().endsWith(".pdf")) found.push(path.join(ddir, f));
      }
    }
  }
  return found;
}

async function indexOne(filePath: string): Promise<IndexEntry | null> {
  try {
    const stat = fs.statSync(filePath);
    const cached = cache.get(filePath);
    if (cached && cached.mtimeMs === stat.mtimeMs && cached.size === stat.size) {
      return cached;
    }

    const buffer = fs.readFileSync(filePath);
    const parsed = await pdfParse(buffer);
    const text = parsed.text ?? "";
    const fields = extractFields(text);

    const rel = path.relative(AppSettings.basePath, filePath).split(path.sep);
    const entry: IndexEntry = {
      filePath,
      county: rel[0] ?? "",
      date: rel[1] ?? "",
      fileName: path.basename(filePath),
      mtimeMs: stat.mtimeMs,
      size: stat.size,
      excerpt: text.slice(0, 500),
      ...fields,
    };

    cache.set(filePath, entry);
    return entry;
  } catch {
    return null;
  }
}

export async function reindex(): Promise<void> {
  if (indexing) return indexing;
  loadCache();
  indexing = (async () => {
    const pdfs = new Set(walkPdfs());
    for (const cached of Array.from(cache.keys())) {
      if (!pdfs.has(cached)) cache.delete(cached);
    }
    for (const filePath of pdfs) {
      await indexOne(filePath);
    }
    persist();
  })();
  try {
    await indexing;
  } finally {
    indexing = null;
  }
}

export async function indexFile(filePath: string): Promise<void> {
  loadCache();
  await indexOne(filePath);
  persist();
}

function toHit(e: IndexEntry): SearchHit {
  const rel = path.relative(AppSettings.basePath, e.filePath).replace(/\\/g, "/");
  const { mtimeMs, ...rest } = e;
  return {
    ...rest,
    relativePath: rel,
    modifiedAt: new Date(mtimeMs).toISOString(),
  };
}

export async function search(query: string): Promise<SearchHit[]> {
  loadCache();
  // If cache is empty, do a first-time index pass.
  if (cache.size === 0) await reindex();

  const q = query.toLowerCase().trim();
  if (!q) return [];

  const hits: SearchHit[] = [];
  for (const entry of cache.values()) {
    if (
      entry.accountNumber.toLowerCase().includes(q) ||
      entry.ownerName.toLowerCase().includes(q) ||
      entry.parcelId.toLowerCase().includes(q) ||
      entry.fileName.toLowerCase().includes(q) ||
      entry.excerpt.toLowerCase().includes(q)
    ) {
      hits.push(toHit(entry));
    }
  }
  return hits.sort((a, b) => (a.modifiedAt < b.modifiedAt ? 1 : -1));
}

export function resolveDownloadPath(relativePath: string): string {
  const normalizedBase = path.resolve(AppSettings.basePath);
  const target = path.resolve(normalizedBase, relativePath);
  if (!target.startsWith(normalizedBase + path.sep) && target !== normalizedBase) {
    throw new Error("Path escapes base directory");
  }
  if (!fs.existsSync(target) || !fs.statSync(target).isFile()) {
    throw new Error("File not found");
  }
  return target;
}

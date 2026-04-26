import fs from "fs";
import path from "path";
import chokidar from "chokidar";
import { AppSettings } from "../config/AppSettings";

type Listener = (event: { filePath: string; county: string; date: string }) => void;

const listeners = new Set<Listener>();
let watcher: chokidar.FSWatcher | undefined;

export function onFileAdded(fn: Listener): () => void {
  listeners.add(fn);
  return () => listeners.delete(fn);
}

function parsePath(filePath: string): { county: string; date: string } | null {
  const rel = path.relative(AppSettings.basePath, filePath);
  const parts = rel.split(path.sep);
  if (parts.length < 3) return null;
  return { county: parts[0], date: parts[1] };
}

export function startFileWatcher(): void {
  fs.mkdirSync(AppSettings.basePath, { recursive: true });
  if (watcher) return;

  watcher = chokidar.watch(AppSettings.basePath, {
    ignoreInitial: true,
    depth: 3,
    awaitWriteFinish: { stabilityThreshold: 500, pollInterval: 100 },
  });

  watcher.on("add", (filePath) => {
    const meta = parsePath(filePath);
    if (!meta) return;
    const event = { filePath, ...meta };
    for (const fn of listeners) {
      try {
        fn(event);
      } catch {
        /* listener errors must not stop the watcher */
      }
    }
  });
}

export function stopFileWatcher(): Promise<void> {
  const w = watcher;
  watcher = undefined;
  return w ? w.close() : Promise.resolve();
}

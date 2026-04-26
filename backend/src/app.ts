import express from "express";
import cors from "cors";
import { AppSettings } from "./config/AppSettings";
import { buildRouter } from "./routes";
import { bootstrapSchedules } from "./services/jobService";
import { onFileAdded, startFileWatcher } from "./jobs/fileWatcher";
import { indexFile, reindex } from "./services/searchService";

const app = express();

// Trust the first upstream proxy (Vite dev proxy, ngrok) so req.ip is the
// real client IP — required by express-rate-limit v7+ to avoid shared-bucket
// lockouts across all users behind the proxy.
app.set("trust proxy", 1);

app.use(
  cors({
    origin: true,
    credentials: true,
    methods: ["GET", "POST", "PATCH", "DELETE"],
    allowedHeaders: ["Content-Type", "Authorization", "ngrok-skip-browser-warning"],
  })
);
app.use(express.json({ limit: "2mb" }));

app.use("/api", buildRouter());

app.get("/health", (_req, res) => res.json({ ok: true }));

app.listen(AppSettings.port, () => {
  console.log(`Backend running on http://localhost:${AppSettings.port}`);
  console.log(`Watching: ${AppSettings.basePath}`);

  startFileWatcher();
  onFileAdded((evt) => {
    console.log(`[file-added] ${evt.county}/${evt.date} ${evt.filePath}`);
    if (evt.filePath.toLowerCase().endsWith(".pdf")) {
      // Index into keyword search cache (existing)
      indexFile(evt.filePath).catch(() => undefined);
      // Feature 13: Also index into FAISS vector store (fire-and-forget)
      import("./services/ragService").then(({ indexDocument, isRagServiceHealthy }) => {
        isRagServiceHealthy().then((healthy) => {
          if (healthy) {
            indexDocument(evt.filePath, evt.county).catch(() => undefined);
          }
        });
      });
    }
  });

  reindex().catch((err) => console.error("Initial reindex failed:", err));
  bootstrapSchedules();
});

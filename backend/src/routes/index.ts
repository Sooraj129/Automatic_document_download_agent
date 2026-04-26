import { Router } from "express";
import rateLimit from "express-rate-limit";
import { handleLogin } from "../controllers/authController";
import { handleStats, handleRecent } from "../controllers/dashboardController";
import {
  handleAdd,
  handleList,
  handleRemove,
  handleReport,
  handleRunNow,
  handleStart,
  handleStop,
  handleUpdate,
} from "../controllers/countyController";
import { handleQuery } from "../controllers/chatController";
import { handleDownload, handleSearch } from "../controllers/searchController";
import {
  handleExtractPage,
  handleExtractPageDownload,
  handleRagQuery,
  handleCountyValidate,
  handleHybridSearch,
  handleRagSearch,
  handleRagDownload,
  handleRagIngest,
} from "../controllers/ragController";
import { requireAuth } from "../middleware/authMiddleware";

const loginLimiter = rateLimit({
  windowMs: 15 * 60 * 1000,
  max: 30,
  standardHeaders: true,
  legacyHeaders: false,
  message: { error: "Too many login attempts \u2014 try again in 15 minutes." },
});

export function buildRouter(): Router {
  const router = Router();

  router.post("/auth/login", loginLimiter, handleLogin);

  // Scraper -> backend reporting endpoint (no auth so the worker can call it)
  router.post("/county/report", handleReport);

  router.use(requireAuth);

  router.get("/dashboard/stats", handleStats);
  router.get("/dashboard/recent", handleRecent);

  router.get("/county/list", handleList);
  router.post("/county/add", handleAdd);
  router.patch("/county/:name", handleUpdate);
  router.delete("/county/:name", handleRemove);
  router.post("/county/start", handleStart);
  router.post("/county/stop", handleStop);
  router.post("/county/run", handleRunNow);

  router.post("/chat/query", handleQuery);

  router.get("/search", handleSearch);
  router.get("/files/download", handleDownload);

  // Feature 15: Page-level PDF extraction
  router.get("/extract-page", handleExtractPage);
  router.get("/extract-page/download", handleExtractPageDownload);
  // Feature 14: Direct RAG query endpoint
  router.post("/rag/query", handleRagQuery);
  // Feature 11: County site validation
  router.get("/county/validate", handleCountyValidate);
  // Feature 17: Hybrid search
  router.get("/search/hybrid", handleHybridSearch);

  // RAG search bridge to Python /search (answer + documents)
  router.post("/search", handleRagSearch);
  router.get("/rag/download", handleRagDownload);
  router.post("/rag/ingest", handleRagIngest);

  return router;
}

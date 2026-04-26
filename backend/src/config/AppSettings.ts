import path from "path";
import dotenv from "dotenv";

dotenv.config();

function required(name: string, fallback?: string): string {
  const v = process.env[name] ?? fallback;
  if (v === undefined || v === "") {
    throw new Error(`Missing required env var: ${name}`);
  }
  return v;
}

export const AppSettings = {
  port: Number(process.env.PORT ?? 5000),
  frontendOrigin: process.env.FRONTEND_ORIGIN ?? "http://localhost:3000",

  basePath: required("BASE_PATH", "F:\\DownloadPropertyAgent\\downloads"),
  countiesConfig: required(
    "COUNTIES_CONFIG",
    path.resolve(__dirname, "counties.json")
  ),
  logsDir: required("LOGS_DIR", "F:\\DownloadPropertyAgent\\logs"),
  scrapersDir: required("SCRAPERS_DIR", "F:\\DownloadPropertyAgent\\scraper"),
  pythonBin: process.env.PYTHON_BIN ?? "python",

  admin: {
    username: process.env.ADMIN_USERNAME ?? "admin",
    password: process.env.ADMIN_PASSWORD ?? "admin",
  },

  jwt: {
    secret: process.env.JWT_SECRET ?? "dev-secret-change-me",
    expiresIn: process.env.JWT_EXPIRES_IN ?? "12h",
  },

  // Feature 13-17: RAG microservice settings
  ragServiceUrl: process.env.RAG_SERVICE_URL ?? "http://localhost:8001",
  extractedOutputDir: required(
    "EXTRACTED_DIR",
    "F:\\DownloadPropertyAgent\\output\\extracted"
  ),
  anthropicApiKey: process.env.ANTHROPIC_API_KEY ?? "",
};

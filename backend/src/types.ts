export interface CountyConfig {
  name: string;
  scraper: string;
  schedule: string;
  enabled: boolean;
  // Feature 11: extended county discovery fields
  base_url?: string;
  search_type?: "account_number" | "parcel_id" | "owner_name";
  requires_login?: boolean;
  scrape_type?: "requests" | "selenium" | "playwright";
  validation_status?: "FREE" | "LIMITED" | "BLOCKED" | "UNKNOWN";
}

export interface CountiesFile {
  counties: CountyConfig[];
}

export type JobStatus = "idle" | "running" | "stopped";

export interface JobState {
  county: string;
  status: JobStatus;
  lastRunAt?: string;
  lastFinishedAt?: string;
  lastNewFiles?: number;
  lastFailed?: number;
  lastError?: string;
}

export interface ScrapeRunReport {
  county: string;
  newFiles: number;
  failed: number;
  timestamp: string;
}

export interface CountyStats {
  county: string;
  total: number;
  byDate: Record<string, number>;
  lastFileAt: string | null;
}

export interface DashboardStats {
  total: number;
  counties: CountyStats[];
  lastUpdated: string | null;
  generatedAt: string;
}

// Feature 13/14: RAG chatbot response shape
export interface RagResponse {
  account_number: string;
  owner_name: string;
  county: string;
  summary: string;
  page_reference: number;
  source_file: string;
  confidence: number;
}

// Feature 15: Page extraction result
export interface PageExtractionResult {
  account: string;
  source_file: string;
  page_number: number;
  output_path: string;
  relative_output: string;
}

// Feature 17: Hybrid search
export type HybridSearchType = "account" | "owner" | "fulltext" | "semantic";

export interface HybridSearchResponse {
  query: string;
  type: HybridSearchType;
  count: number;
  hits: unknown[];
}

// RAG search — POST /api/search
export interface RagSearchDocument {
  file_name: string;
  file_path: string;
  county: string;
  page_number: number | null;
  account_number: string;
  owner_name: string;
  matched_text: string;
  score: number;
}

export interface RagSearchResponse {
  query: string;
  answer: string;
  documents: RagSearchDocument[];
}

// Feature 11: County validation result
export interface CountyValidationResult {
  name: string;
  base_url: string;
  validation_status: "FREE" | "LIMITED" | "BLOCKED" | "UNKNOWN";
  http_status: number | null;
  requires_login: boolean;
  has_antibot: boolean;
  checked_at: string;
}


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
  jobs: JobState[];
}

export interface CountyConfig {
  name: string;
  scraper: string;
  schedule: string;
  enabled: boolean;
  base_url?: string;
  search_type?: string;
  requires_login?: boolean;
  scrape_type?: string;
  validation_status?: "FREE" | "LIMITED" | "BLOCKED" | "UNKNOWN";
}

export interface CountyListItem extends CountyConfig {
  job: JobState;
  stats: CountyStats;
}

export interface RecentFile {
  county: string;
  date: string;
  fileName: string;
  filePath: string;
  modifiedAt: string;
}

export interface SearchHit {
  county: string;
  date: string;
  fileName: string;
  filePath: string;
  relativePath: string;
  accountNumber: string;
  ownerName: string;
  parcelId: string;
  excerpt: string;
  modifiedAt: string;
  page_number?: number;
  similarity_score?: number;
}

export interface SearchResponse {
  query: string;
  count: number;
  hits: SearchHit[];
}

export type MessageRole = "user" | "assistant";

export interface Message {
  id: string;
  role: MessageRole;
  content: string;
  timestamp: Date;
}

// Feature 13/14: RAG chatbot structured response
export interface RagResponse {
  account_number: string;
  owner_name: string;
  county: string;
  summary: string;
  page_reference: number;
  source_file: string;
  confidence: number;
}

// Extended message type with optional RAG data
export interface ChatMessage extends Message {
  structured?: RagResponse;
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
  hits: SearchHit[];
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

// Feature 11: County validation
export interface CountyValidationResult {
  name: string;
  base_url: string;
  validation_status: "FREE" | "LIMITED" | "BLOCKED" | "UNKNOWN";
  http_status: number | null;
  requires_login: boolean;
  has_antibot: boolean;
  checked_at: string;
}

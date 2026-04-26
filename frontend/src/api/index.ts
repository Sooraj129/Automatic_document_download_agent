import { api, persistSession, SessionUser } from "./client";
import {
  CountyConfig,
  CountyListItem,
  CountyValidationResult,
  DashboardStats,
  HybridSearchResponse,
  HybridSearchType,
  JobState,
  PageExtractionResult,
  RagResponse,
  RagSearchResponse,
  RecentFile,
  SearchResponse,
} from "../types";

export async function login(username: string, password: string): Promise<SessionUser> {
  const { data } = await api.post<{ token: string; user: SessionUser }>(
    "/auth/login",
    { username, password }
  );
  persistSession(data.token, data.user);
  return data.user;
}

export async function fetchStats(): Promise<DashboardStats> {
  const { data } = await api.get<DashboardStats>("/dashboard/stats");
  return data;
}

export async function fetchRecent(limit = 20): Promise<RecentFile[]> {
  const { data } = await api.get<RecentFile[]>("/dashboard/recent", {
    params: { limit },
  });
  return data;
}

export async function fetchCounties(): Promise<CountyListItem[]> {
  const { data } = await api.get<CountyListItem[]>("/county/list");
  return data;
}

export async function addCounty(input: CountyConfig): Promise<CountyConfig> {
  const { data } = await api.post<CountyConfig>("/county/add", input);
  return data;
}

export async function startCounty(name: string): Promise<JobState> {
  const { data } = await api.post<JobState>("/county/start", { name });
  return data;
}

export async function stopCounty(name: string): Promise<JobState> {
  const { data } = await api.post<JobState>("/county/stop", { name });
  return data;
}

export async function runCountyNow(name: string): Promise<JobState> {
  const { data } = await api.post<JobState>("/county/run", { name });
  return data;
}

export async function searchDocuments(query: string): Promise<SearchResponse> {
  const { data } = await api.get<SearchResponse>("/search", {
    params: { q: query },
  });
  return data;
}

export async function downloadDocument(relativePath: string, fileName: string): Promise<void> {
  const { data } = await api.get<Blob>("/files/download", {
    params: { path: relativePath },
    responseType: "blob",
  });
  const url = URL.createObjectURL(data);
  const a = document.createElement("a");
  a.href = url;
  a.download = fileName;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

/** Feature 14: Chat — returns text answer + optional structured RAG data. */
export async function chat(
  query: string,
  model?: string
): Promise<{ text: string; structured: RagResponse | null }> {
  const { data } = await api.post<{
    answer: string;
    structured: RagResponse | null;
  }>("/chat/query", { query, model });
  return { text: data.answer, structured: data.structured ?? null };
}

/** Feature 15: Extract the PDF page containing an account number. */
export async function extractPageApi(
  account: string
): Promise<PageExtractionResult> {
  const { data } = await api.get<PageExtractionResult>("/extract-page", {
    params: { account },
  });
  return data;
}

/** Download the extracted page PDF as a file. */
export async function downloadExtractedPage(account: string, fileName: string): Promise<void> {
  const { data } = await api.get<Blob>("/extract-page/download", {
    params: { account },
    responseType: "blob",
  });
  const url = URL.createObjectURL(data);
  const a = document.createElement("a");
  a.href = url;
  a.download = fileName;
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

/** Feature 17: Hybrid search with selectable mode. */
export async function hybridSearchApi(
  q: string,
  type: HybridSearchType,
  county?: string
): Promise<HybridSearchResponse> {
  const { data } = await api.get<HybridSearchResponse>("/search/hybrid", {
    params: { q, type, ...(county ? { county } : {}) },
  });
  return data;
}

/** Feature 11: Fetch county site validation results. */
export async function fetchCountyValidations(): Promise<CountyValidationResult[]> {
  const { data } = await api.get<CountyValidationResult[]>("/county/validate");
  return data;
}

/** RAG search — synthesized answer + matching documents. */
export async function ragSearch(
  query: string,
  topK?: number,
  model?: string
): Promise<RagSearchResponse> {
  const { data } = await api.post<RagSearchResponse>("/search", {
    query,
    top_k: topK,
    model,
  });
  return data;
}

/** Open the PDF in a new tab (streamed through the Node proxy). */
export function viewRagPdfUrl(filePath: string): string {
  const token = localStorage.getItem("dpa.token") ?? "";
  const base = "/api/rag/download";
  const params = new URLSearchParams({ file: filePath });
  if (token) params.set("token", token);
  return `${base}?${params.toString()}`;
}

/** Download a PDF via the Node proxy (streams from Python /download). */
export async function downloadRagPdf(
  filePath: string,
  fileName: string
): Promise<void> {
  const { data } = await api.get<Blob>("/rag/download", {
    params: { file: filePath },
    responseType: "blob",
  });
  const url = URL.createObjectURL(data);
  const a = document.createElement("a");
  a.href = url;
  a.download = fileName || "document.pdf";
  document.body.appendChild(a);
  a.click();
  a.remove();
  URL.revokeObjectURL(url);
}

/** Open the PDF in a new tab via a blob so Authorization headers can attach. */
export async function viewRagPdf(filePath: string): Promise<void> {
  const { data } = await api.get<Blob>("/rag/download", {
    params: { file: filePath },
    responseType: "blob",
  });
  const url = URL.createObjectURL(data);
  window.open(url, "_blank", "noopener,noreferrer");
  // Intentionally not revoking immediately — new tab still needs it.
  setTimeout(() => URL.revokeObjectURL(url), 60_000);
}

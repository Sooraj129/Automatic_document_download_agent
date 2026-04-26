/**
 * chatService.ts — Feature 14: Claude-powered chatbot with rule-based fallback
 *
 * answer() now calls the Python RAG service (Claude API) when available.
 * If the RAG service is down, it silently falls back to the original
 * rule-based responses — guaranteeing the chatbot always responds.
 */

import { getDashboardStats, getCountyStats, countFilesAddedSince } from "./statsService";
import { getAllJobStates, getJobState } from "./jobService";
import { readCounties } from "./countyService";
import { isRagServiceHealthy, ragQuery } from "./ragService";
import { RagResponse } from "../types";

const TODAY = () => new Date().toISOString().slice(0, 10);

// ── Entity detection ────────────────────────────────────────────────────────

function findCountyMention(query: string): string | undefined {
  const q = query.toLowerCase();
  return readCounties().find((c) => q.includes(c.name.toLowerCase()))?.name;
}

const ACCOUNT_RE = /\b([0-9]{5,}[A-Z0-9\-]*)\b/i;

function detectAccountNumber(query: string): string | undefined {
  const m = ACCOUNT_RE.exec(query);
  return m?.[1];
}

// ── Rule-based fallback (preserved verbatim from original) ──────────────────

function ruleBasedAnswer(query: string): string {
  const q = query.toLowerCase().trim();
  if (!q)
    return "Ask me about counties, totals, today's downloads, or job status.";

  const mentioned = findCountyMention(q);

  if (q.includes("today")) {
    const today = TODAY();
    if (mentioned) {
      const s = getCountyStats(mentioned);
      return `${mentioned} downloaded ${s.byDate[today] ?? 0} document(s) today.`;
    }
    const stats = getDashboardStats();
    const sum = stats.counties.reduce(
      (acc, c) => acc + (c.byDate[today] ?? 0),
      0
    );
    return `Across all counties, ${sum} document(s) were downloaded today.`;
  }

  if (q.includes("new") || q.includes("recent")) {
    const last24h = Date.now() - 24 * 60 * 60 * 1000;
    const n = countFilesAddedSince(last24h);
    return `${n} file(s) added in the last 24 hours.`;
  }

  if (q.includes("active") || q.includes("running")) {
    const running = getAllJobStates().filter((s) => s.status === "running");
    if (!running.length) return "No counties are currently running.";
    return `Running: ${running.map((r) => r.county).join(", ")}.`;
  }

  if (q.includes("status") && mentioned) {
    const state = getJobState(mentioned);
    return `${mentioned}: status=${state.status}, lastRun=${
      state.lastRunAt ?? "never"
    }, lastNew=${state.lastNewFiles ?? 0}, lastFailed=${state.lastFailed ?? 0}.`;
  }

  if (mentioned) {
    const s = getCountyStats(mentioned);
    return `${mentioned} has ${s.total} total document(s).`;
  }

  if (
    q.includes("total") ||
    q.includes("how many") ||
    q.includes("count")
  ) {
    const stats = getDashboardStats();
    return `Total documents across all counties: ${stats.total}.`;
  }

  return "Try: 'How many documents today?', 'HCAD total count?', 'Any new files?', or ask about a specific account number.";
}

// ── Public API ──────────────────────────────────────────────────────────────

export interface ChatAnswer {
  text: string;
  structured?: RagResponse;
}

/**
 * Answer a user query.
 * 1. If the RAG service is healthy, use the Claude-powered pipeline.
 * 2. Otherwise fall back to rule-based responses.
 */
export async function answer(query: string, model?: string): Promise<ChatAnswer> {
  const trimmed = query.trim();
  if (!trimmed) {
    return {
      text: "Ask me about counties, totals, today's downloads, or a specific account number.",
    };
  }

  const ragAvailable = await isRagServiceHealthy();

  if (ragAvailable) {
    try {
      const county = findCountyMention(trimmed);
      const account = detectAccountNumber(trimmed);
      const ragResult = await ragQuery(trimmed, county, account, model);
      return {
        text: ragResult.summary,
        structured: ragResult,
      };
    } catch (err) {
      // RAG service responded but the query itself failed — fall back gracefully
      console.warn("[chatService] RAG query failed, using rule-based fallback:", err);
    }
  }

  return { text: ruleBasedAnswer(trimmed) };
}

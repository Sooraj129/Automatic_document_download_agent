import React, { useEffect, useRef, useState } from "react";
import { chat, downloadRagPdf, ragSearch, viewRagPdf } from "../api";
import { ChatMessage, RagResponse, RagSearchDocument } from "../types";

const seed: ChatMessage = {
  id: "seed",
  role: "assistant",
  content:
    "Hello! I'm your property document assistant. Ask me anything — I'll search your documents and give you an answer.\n\nTry: an account number, owner name, or questions like 'How many Dallas documents?'",
  timestamp: new Date(),
};

interface AssistantChatMessage extends ChatMessage {
  documents?: RagSearchDocument[];
  structured?: RagResponse;
}

/* ─── Source document grid ─────────────────────────────────────────── */

function SourcesGrid({ documents }: { documents: RagSearchDocument[] }) {
  if (!documents || documents.length === 0) return null;

  const onView = async (doc: RagSearchDocument) => {
    try { await viewRagPdf(doc.file_path); }
    catch (err) { alert("Failed to open PDF: " + (err as Error).message); }
  };

  const onDownload = async (doc: RagSearchDocument) => {
    try { await downloadRagPdf(doc.file_path, doc.file_name); }
    catch (err) { alert("Failed to download PDF: " + (err as Error).message); }
  };

  return (
    <div className="sources-section">
      <strong className="sources-label">
        📄 Related Documents ({documents.length})
      </strong>
      <div className="source-grid">
        {documents.map((doc, i) => (
          <div key={`${doc.file_path}-${i}`} className="source-card">
            <div className="source-card-name">{doc.file_name || "document.pdf"}</div>
            <div className="source-card-meta">
              {doc.county && <span className="source-tag">{doc.county}</span>}
              {doc.page_number != null && <span className="source-tag">pg {doc.page_number}</span>}
              {doc.score > 0 && (
                <span className="source-tag source-tag--score">
                  {Math.round(doc.score * 100)}%
                </span>
              )}
            </div>
            {doc.matched_text && (
              <div className="source-card-excerpt">{doc.matched_text}</div>
            )}
            <div className="source-card-actions">
              <button className="source-btn source-btn--view" onClick={() => onView(doc)}>
                👁 View
              </button>
              <button className="source-btn source-btn--dl" onClick={() => onDownload(doc)}>
                ⬇ Download
              </button>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}

/* ─── Chat page ─────────────────────────────────────────────────── */

export const ChatbotPage: React.FC = () => {
  const [messages, setMessages] = useState<AssistantChatMessage[]>([seed]);
  const [value, setValue] = useState("");
  const [busy, setBusy] = useState(false);
  const [selectedModel, setSelectedModel] = useState<string>("gemini");
  const bottomRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    bottomRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, busy]);

  const send = async () => {
    const query = value.trim();
    if (!query) return;
    setValue("");
    setMessages((prev) => [
      ...prev,
      {
        id: `${Date.now()}-u`,
        role: "user",
        content: query,
        timestamp: new Date(),
      },
    ]);
    setBusy(true);

    try {
      // ragSearch returns {answer, documents} — the answer comes from the LLM
      // chat returns rule-based or RAG answer
      const [searchResult, chatResult] = await Promise.allSettled([
        ragSearch(query, undefined, selectedModel),
        chat(query, selectedModel),
      ]);

      let content = "";
      let documents: RagSearchDocument[] | undefined;

      // Get documents from ragSearch
      if (searchResult.status === "fulfilled") {
        documents = searchResult.value.documents;
        // The ragSearch answer is from the LLM (Gemini/DeepSeek) — use it directly
        if (searchResult.value.answer) {
          content = searchResult.value.answer;
        }
      }

      // If ragSearch didn't give us an answer, try the chat endpoint
      if (!content && chatResult.status === "fulfilled") {
        content = chatResult.value.text;
      }

      // Final fallback
      if (!content) {
        content = documents && documents.length > 0
          ? `Found ${documents.length} matching document(s). See the documents below.`
          : "I couldn't find any matching documents. Try a different search term.";
      }

      setMessages((prev) => [
        ...prev,
        {
          id: `${Date.now()}-a`,
          role: "assistant",
          content,
          documents,
          timestamp: new Date(),
        },
      ]);
    } catch {
      setMessages((prev) => [
        ...prev,
        {
          id: `${Date.now()}-e`,
          role: "assistant",
          content: "Backend unavailable. Please retry.",
          timestamp: new Date(),
        },
      ]);
    } finally {
      setBusy(false);
    }
  };

  return (
    <div className="page chat-page">
      <div className="page-header">
        <h1>💬 Document Assistant</h1>
        <div className="model-selector">
          <select
            id="model-select"
            value={selectedModel}
            onChange={(e) => setSelectedModel(e.target.value)}
          >
            <option value="gemini">✨ Gemini</option>
            <option value="deepseek">🔮 DeepSeek</option>
            <option value="groq">⚡ Groq (Llama 3.3 70B)</option>
          </select>
        </div>
      </div>

      <div className="chat-window">
        {messages.map((m) => (
          <div key={m.id} className={`chat-msg chat-msg--${m.role}`}>
            <div className="chat-bubble" style={{ whiteSpace: "pre-wrap" }}>{m.content}</div>
            {m.role === "assistant" && m.documents && (
              <SourcesGrid documents={m.documents} />
            )}
          </div>
        ))}
        {busy && (
          <div className="chat-msg chat-msg--assistant">
            <div className="chat-bubble typing-indicator">
              <span className="dot"></span>
              <span className="dot"></span>
              <span className="dot"></span>
            </div>
          </div>
        )}
        <div ref={bottomRef} />
      </div>

      <div className="chat-input">
        <input
          value={value}
          onChange={(e) => setValue(e.target.value)}
          onKeyDown={(e) => e.key === "Enter" && send()}
          placeholder="Ask anything about your documents…"
          disabled={busy}
        />
        <button onClick={send} disabled={busy || !value.trim()}>
          {busy ? "…" : "Send"}
        </button>
      </div>
    </div>
  );
};

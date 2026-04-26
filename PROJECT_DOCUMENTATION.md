# Property Document Agent - Full Flow Documentation

This document provides a comprehensive overview of the system architecture, data flow, and key functions used in the project.

---

## **1. Visual System Architecture**

```mermaid
graph TD
    subgraph "Data Acquisition Layer (Python)"
        A[Scraper Scheduler] -->|Triggers| B[County Scrapers]
        B -->|Downloads| C[PDF Documents]
        B -->|Report| D[Backend API]
    end

    subgraph "Processing Layer (Node.js)"
        D -->|Update Stats| E[Dashboard DB]
        F[File Watcher] -->|Detects New PDF| G[Metadata Extractor]
        G -->|Save| H[JSON Search Index]
        F -->|Triggers| I[RAG Service Client]
    end

    subgraph "AI & RAG Layer (Python FastAPI)"
        I -->|Index Document| J[FAISS Vector Store]
        K[Chatbot UI] -->|Query| L[RAG Engine]
        L -->|Retrieve| J
        L -->|LLM Response| K
    end

    subgraph "Frontend Layer (React)"
        M[Dashboard] <--> D
        N[Search Page] <--> D
        K <--> L
    end
```

---

## **2. Full End-to-End Flow**

### **Step 1: Automated Scraping**
- **Trigger**: The `apscheduler` in `scraper/main.py` fires based on a cron schedule.
- **Action**: County-specific modules (e.g., `hcad.py`) use Playwright or Requests to find new PDFs.
- **Function**: `save_pdf()` in `common.py` ensures files are saved to `downloads/<County>/<Date>/`.
- **Completion**: `post_report()` sends the run summary (files saved, failures) to the Node.js backend.

### **Step 2: Real-time Indexing**
- **Detection**: `startFileWatcher()` in the backend uses `chokidar` to monitor the `downloads` directory.
- **Metadata Extraction**: `indexOne()` in `searchService.ts` parses the PDF text immediately to extract:
    - Account Number
    - Owner Name
    - Parcel ID
- **AI Sync**: `indexDocument()` in `ragService.ts` sends the file path to the FastAPI RAG service.

### **Step 3: Vectorization & Storage**
- **FastAPI Endpoint**: The `/index` endpoint in `rag_service/app.py` receives the new file.
- **Chunking**: `pdf_processor.py` breaks the PDF into smaller text segments.
- **Embedding**: `embedder.py` converts text into numerical vectors.
- **FAISS**: The vectors are stored in the FAISS index for semantic search.

### **Step 4: AI Query (Chatbot)**
- **User Input**: User asks a question in the Chatbot UI.
- **Hybrid Search**: The system performs both **Semantic Search** (finding meaning) and **Keyword Search** (finding exact matches like account numbers).
- **LLM Context**: The most relevant chunks are sent to the LLM (Llama 3, Gemini, or DeepSeek) along with the user's question.
- **Response**: The AI generates a factual answer based ONLY on the property documents.

---

## **3. Key Functions Reference**

### **Scraper (Python)**
| Function | File | Description |
| :--- | :--- | :--- |
| `run_county()` | `main.py` | Orchestrates the execution of a single county's scraping logic. |
| `save_pdf()` | `common.py` | Handles directory creation, filename cleaning, and deduplication. |
| `post_report()` | `common.py` | Communicates scraper results back to the main dashboard. |

### **Backend (Node.js)**
| Function | File | Description |
| :--- | :--- | :--- |
| `startFileWatcher()` | `fileWatcher.ts` | Monitors the filesystem for any new PDF downloads. |
| `indexFile()` | `searchService.ts` | Performs high-speed text extraction and regex-based field detection. |
| `queryRag()` | `ragService.ts` | Acts as a bridge between the Frontend and the Python RAG service. |

### **RAG Service (Python FastAPI)**
| Function | File | Description |
| :--- | :--- | :--- |
| `rag_query()` | `app.py` | The main entry point for the chatbot to get AI-powered answers. |
| `hybrid_search()` | `hybrid_search.py` | Combines FAISS vector hits with BM25 keyword hits for accuracy. |
| `extract_page_as_pdf()` | `pdf_extractor.py` | Dynamically creates a new PDF containing only the page matching a specific account. |

---

## **4. Troubleshooting Your Connection Issue**

If you see `http://localhost:443/` errors in your browser console:
1. **Cause**: The Vite development server was incorrectly configured to use port 443 for Hot Module Replacement (HMR).
2. **Fix**: I have updated `vite.config.ts` to remove the `hmr: { clientPort: 443 }` setting.
3. **Action**: Restart your frontend development server (`npm run dev`) and clear your browser cache.

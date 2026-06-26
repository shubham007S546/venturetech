# DocuTrust 🛡️
## Enterprise Advanced RAG Platform with Automated Self-Correction

DocuTrust is a full-stack AI document intelligence platform built on a **Corrective RAG (CRAG)** architecture. Upload corporate PDFs, ask natural language questions, and receive validated, cited answers — with real-time agent transparency.

---

## Architecture

```
┌──────────────────────────────────────────────────────────────┐
│  Split-Pane UI  │  Agent Log Stream  │  Validated Answer     │
│  (Drop PDFs)    │  (Real-time steps) │  + Citations          │
└──────────────────┬──────────────────────────────────────────┘
                   │ FastAPI + SSE
┌──────────────────▼──────────────────────────────────────────┐
│               CRAG Pipeline (LangGraph)                      │
│   Retrieve → Grade → [Rewrite → Web Search] → Generate       │
│                                             → Self-Correct   │
└──────────────────┬──────────────────────────────────────────┘
                   │
          MongoDB + In-Memory Vector Store
```

---

## Tech Stack

| Layer     | Technology                        |
|-----------|-----------------------------------|
| UI        | HTML5 / Vanilla CSS / ES Modules  |
| Backend   | FastAPI + Uvicorn                 |
| AI Agents | LangGraph (CRAG pattern)          |
| LLM       | OpenAI GPT-4o-mini                |
| Embeddings| sentence-transformers (MiniLM-L6) |
| DB        | MongoDB (Motor async driver)      |
| PDF Parse | PyMuPDF                           |
| Web Search| Tavily / DuckDuckGo fallback      |

---

## Quick Start

### 1. Clone & Setup Backend

```bash
cd backend
pip install -r requirements.txt
```

### 2. Configure Environment

```bash
cp .env.example .env
# Edit .env and add your OPENAI_API_KEY
```

### 3. Start Backend

```bash
cd backend
python main.py
# OR
uvicorn main:app --reload --host 0.0.0.0 --port 8000
```

### 4. Open Frontend

Open `frontend/index.html` in your browser.
Or use a simple server:
```bash
cd frontend
python -m http.server 3000
# Navigate to http://localhost:3000
```

---

## API Endpoints

| Method | Endpoint           | Description                      |
|--------|--------------------|----------------------------------|
| GET    | `/health`          | Backend health + vector store size|
| POST   | `/upload`          | Upload and index a PDF           |
| GET    | `/documents`       | List all uploaded documents      |
| DELETE | `/documents/{id}`  | Remove a document                |
| POST   | `/query`           | Run CRAG pipeline (JSON)         |
| POST   | `/query/stream`    | Run CRAG pipeline (SSE stream)   |
| GET    | `/sessions`        | List query history               |

---

## CRAG Pipeline

```
User Query
    │
    ▼
[Retriever]  ──── Semantic search via sentence-transformers embeddings
    │
    ▼
[Grader]     ──── LLM relevance scoring per chunk
    │
    ├── Sufficient relevance? ──→ [Generator] → [Self-Correction] → Answer
    │
    └── Low relevance?
            │
            ▼
        [Rewriter] ──── Query optimization via LLM
            │
            ▼
        [Re-Retriever] ──── Second semantic pass
            │
            ▼
        [Web Search] ──── Tavily / DuckDuckGo fallback
            │
            ▼
        [Generator] → [Self-Correction] → Answer
```

---

## Environment Variables

| Variable           | Default                      | Description              |
|--------------------|------------------------------|--------------------------|
| `OPENAI_API_KEY`   | *(required for live answers)*| OpenAI API key           |
| `OPENAI_MODEL`     | `gpt-4o-mini`                | LLM model name           |
| `MONGODB_URI`      | `mongodb://localhost:27017`  | MongoDB connection string |
| `MONGODB_DB`       | `docutrust`                  | Database name            |
| `TAVILY_API_KEY`   | *(optional)*                 | Tavily web search key    |

---

## Project Structure

```
venturetechmajor/
├── backend/
│   ├── main.py              # FastAPI app
│   ├── config.py            # Settings
│   ├── requirements.txt
│   ├── .env.example
│   ├── agents/
│   │   ├── crag_graph.py    # LangGraph CRAG pipeline
│   │   ├── retriever.py     # Semantic retrieval node
│   │   ├── grader.py        # Relevance grader node
│   │   ├── rewriter.py      # Query rewriter node
│   │   ├── web_search.py    # Web fallback node
│   │   └── generator.py     # Answer + citation generator
│   ├── db/
│   │   └── mongo.py         # MongoDB async connection
│   ├── models/
│   │   ├── document.py      # Pydantic models
│   │   └── session.py
│   └── services/
│       ├── pdf_parser.py    # PyMuPDF extraction
│       ├── embedder.py      # Sentence-transformers
│       └── vector_store.py  # In-memory vector store
└── frontend/
    ├── index.html           # Split-pane UI
    ├── styles/main.css      # Dark glassmorphism theme
    └── scripts/
        ├── app.js           # Main controller
        ├── upload.js        # PDF drag-drop handler
        ├── query.js         # Query + SSE streaming
        └── renderer.js      # Answer + citation renderer
```

---

## Demo Mode

Without an `OPENAI_API_KEY`, DocuTrust runs in **demo mode**:
- Embeddings still work (sentence-transformers runs locally)
- Relevance grading uses embedding cosine similarity
- Answers show a placeholder explaining what would appear with a live key

---

*Built with ❤️ using LangGraph, FastAPI, and sentence-transformers.*

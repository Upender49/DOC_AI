# DocAI — Intelligent Repository Documentation Generator Using Multi-Agent LLM Pipelines

[![FastAPI](https://img.shields.io/badge/FastAPI-0.128-009688.svg?style=flat&logo=FastAPI&logoColor=white)](https://fastapi.tiangolo.com)
[![React](https://img.shields.io/badge/React-18.x-61DAFB.svg?style=flat&logo=React&logoColor=black)](https://react.dev)
[![TypeScript](https://img.shields.io/badge/TypeScript-5.x-3178C6.svg?style=flat&logo=TypeScript&logoColor=white)](https://www.typescriptlang.org)
[![FAISS](https://img.shields.io/badge/FAISS-Vector%20Search-blue.svg)](https://github.com/facebookresearch/faiss)
[![Tree--sitter](https://img.shields.io/badge/Tree--sitter-AST%20Parsing-orange.svg)](https://tree-sitter.github.io)
[![OpenRouter](https://img.shields.io/badge/OpenRouter-Free%20LLM%20Inference-6B46C1.svg)](https://openrouter.ai)

DocAI is a software documentation application that ingests public GitHub repositories, builds a semantic vector knowledge base using Tree-sitter and FAISS, and synthesizes 6 distinct types of software engineering documents grounded in the source code using a 6-agent LLM pipeline.

---

## 🌟 Key Features

1. **Secure Repository Ingestion**:
   - Clones public GitHub repositories via shallow clone (`depth=1`).
   - URL validation, SSRF filtering (blocks private IPs, AWS metadata, localhost), and strict directory/extension exclusion filters (`node_modules`, `.git`, binary artifacts, large files).

2. **Structural Code Parsing & Chunking**:
   - Parses codebases with **Tree-sitter** for Python, JavaScript, TypeScript, Go, Java, C#, and more.
   - Extracts functions, classes, methods, imports, and API routes with exact source file and line-range tracking (`[file:line_start-line_end]`).
   - Falls back gracefully to windowed text chunking when structural parsing is unavailable.

3. **Local RAG & Vector Knowledge Base**:
   - Generates 384-dimension embeddings locally with **sentence-transformers** (`all-MiniLM-L6-v2`) without third-party embedding API costs.
   - Stores and searches high-dimensional vectors with **FAISS** (`IndexFlatIP`) paired with JSON metadata sidecars.

4. **6 Specialized Agent Architecture**:
   - **Agent 1: Repository Analysis Agent**: Ingestion, manifest scanning, language & framework detection.
   - **Agent 2: Knowledge Base Agent**: AST parsing, embedding generation, FAISS index construction.
   - **Agent 3: Retrieval Agent**: Multi-query retrieval tailored to each document type.
   - **Agent 4: Documentation Agent**: Document synthesis with OpenRouter free LLMs and citation enforcement.
   - **Agent 5: Diagram Generation Agent**: Mermaid architecture/sequence diagrams with automatic error correction and bounded retries.
   - **Agent 6: Report Assembly Agent**: Compilation and export to PDF (**ReportLab**), DOCX (**python-docx**), and Markdown.

5. **6 Standard Document Types**:
   - **SRS**: Software Requirements Specification (IEEE-830/29148 aligned, functional & non-functional requirements, traceability).
   - **SDD**: Software Design Document (Architectural design, component interactions, data models, limitations).
   - **API Reference**: Extracted HTTP routes, methods, path schemas, parameters, and error responses.
   - **Architecture Guide**: Technology stack breakdown, data flow, component diagrams.
   - **Deployment Guide**: Prerequisites, environment variables, startup commands, Dockerization.
   - **README.md**: Comprehensive project summary, feature lists, quickstart guides.

6. **Full-Featured React & Tailwind UI**:
   - Dashboard with statistics and recent repositories.
   - Real-time job status tracking (`queued`, `cloning`, `parsing`, `indexing`, `generating`, `completed`).
   - Repository insights view and document selector.
   - Single-click direct downloads for PDF, DOCX, and Markdown.
   - Live diagnostics page showing SQLite, FAISS, and OpenRouter status.

---

## 🏗️ System Architecture

```mermaid
flowchart TD
    User["Web Browser\n(React + Tailwind + Vite)"]
    FastAPI["FastAPI REST API\n(Uvicorn)"]
    SQLite[("SQLite DB\n(Job & Repo Metadata)")]
    Orchestrator["Agent Orchestrator\n(Async Background Tasks)"]

    A1["Agent 1: Repo Analysis"]
    A2["Agent 2: Knowledge Base"]
    A3["Agent 3: Retrieval"]
    A4["Agent 4: Documentation"]
    A5["Agent 5: Diagram Generation"]
    A6["Agent 6: Report Assembly"]

    Git["Git Shallow Clone"]
    TreeSitter["Tree-sitter AST Parser"]
    SentenceTransformers["Sentence-Transformers\n(all-MiniLM-L6-v2)"]
    FAISS[("FAISS Vector Index")]
    OpenRouter["OpenRouter Free Models\n(Llama 3.1 / Gemma 2)"]
    Exporters["PDF (ReportLab)\nDOCX (python-docx)\nMarkdown"]

    User <-->|"REST API (Axios)"| FastAPI
    FastAPI <--> SQLite
    FastAPI -->|"Trigger Pipeline"| Orchestrator

    Orchestrator --> A1
    A1 --> Git
    A1 --> TreeSitter
    
    Orchestrator --> A2
    A2 --> SentenceTransformers
    A2 --> FAISS

    Orchestrator --> A3
    A3 <--> FAISS

    Orchestrator --> A4
    A4 <--> OpenRouter

    Orchestrator --> A5
    A5 <--> OpenRouter

    Orchestrator --> A6
    A6 --> Exporters
    Exporters -->|"Download PDF/DOCX/MD"| User
```

---

## 🚀 Quickstart Guide

### 1. Prerequisites
- **Python 3.10+** (Python 3.12 verified)
- **Node.js 18+** & **npm**
- **Git**

### 2. Environment Setup

Copy `.env.example` to `.env`:
```bash
cp .env.example .env
```

Configure your OpenRouter API key in `.env`:
```env
OPENROUTER_API_KEY=sk-or-v1-your-key-here
OPENROUTER_MODEL=meta-llama/llama-3.1-8b-instruct:free
OPENROUTER_FALLBACK_MODEL=google/gemma-2-9b-it:free
```
*(Note: If no API key is configured, the application functions in offline mode, generating complete placeholder technical structures and metadata summaries).*

### 3. Backend Setup & Startup

Install backend dependencies:
```bash
pip install -r backend/requirements.txt
```

Start the FastAPI backend server:
```bash
cd backend
py -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload
```
API docs available at: `http://127.0.0.1:8000/api/docs`

### 4. Frontend Setup & Startup

In a separate terminal, start the React dev server:
```bash
cd frontend
npm run dev
```
Open `http://localhost:5173` in your browser.

---

## 🧪 Testing

The test suite includes 52 unit tests and end-to-end integration tests using local test fixtures.

Run all tests:
```bash
cd backend
py -m pytest -v
```

Run unit tests only:
```bash
cd backend
py -m pytest tests/unit/ -v
```

Run end-to-end integration tests:
```bash
cd backend
py -m pytest tests/integration/ -v
```

---

## 📁 Repository Structure

```text
DOC_AI/
├── ARCHITECTURE.md          # Complete architecture design specification
├── IMPLEMENTATION_PLAN.md   # Phased implementation tracking
├── PROJECT_AUDIT.md         # Baseline audit report
├── TEST_PLAN.md             # Automated test strategies and execution matrix
├── README.md                # Project documentation
├── .env.example             # Environment configuration template
├── .gitignore               # Ignored artifacts, indices, caches
│
├── backend/
│   ├── app/
│   │   ├── main.py          # FastAPI application entrypoint with CORS & routes
│   │   ├── api/routes/      # REST API: health, repositories, jobs, documents
│   │   ├── core/            # Configuration, logging, exception handlers
│   │   ├── database/        # SQLite models, engine & CRUD repository
│   │   ├── schemas/         # Pydantic v2 validation models
│   │   ├── ingestion/       # URL validator, Git shallow cloner, language detector
│   │   ├── parsing/         # Tree-sitter AST parser, code chunker
│   │   ├── knowledge_base/  # FAISS vector store & embeddings manager
│   │   ├── rag/             # Retriever, token budget context builder, prompt builder
│   │   ├── agents/          # The 6 specialized agents & Orchestrator
│   │   ├── diagrams/        # Mermaid generator, validator & mermaid.ink renderer
│   │   └── providers/       # OpenRouter client & local sentence-transformers
│   ├── tests/
│   │   ├── unit/            # 52 unit tests for core modules
│   │   ├── integration/     # End-to-end ingestion and RAG tests
│   │   └── fixtures/        # Local fixture repo for offline deterministic testing
│   └── requirements.txt
│
└── frontend/
    ├── src/
    │   ├── api/client.ts    # Axios REST client with TypeScript types
    │   ├── layouts/         # App sidebar and top bar layout
    │   ├── pages/           # Dashboard, NewAnalysis, JobProgress, Overview, Documents, Diagnostics, Settings
    │   ├── App.tsx          # React Router v6 setup
    │   └── main.tsx         # Root mounting point
    ├── package.json
    └── vite.config.ts
```

---

## 🛡️ Security & Privacy
- **No Secret Leakage**: API keys and environment variables are strictly backend-confined and never returned in logs or responses.
- **SSRF Hardening**: URL parser rejects localhost, RFC1918 private IP subnets, link-local addresses, and cloud provider metadata IPs.
- **Safe Sandboxing**: Analyzed repository scripts and build tools are never executed.
- **Path Traversal Protection**: Document download routes strictly enforce that served paths remain within the dedicated storage sandbox.

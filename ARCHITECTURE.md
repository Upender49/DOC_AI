# ARCHITECTURE — DocAI

**Version:** 1.0  
**Date:** 2026-10-12

---

## System Overview

DocAI is a multi-agent AI platform that ingests public GitHub repositories, builds a semantic knowledge base, and generates professional software documentation using Retrieval-Augmented Generation (RAG).

---

## High-Level Architecture

```mermaid
flowchart TD
    USER["Browser\n(React / TypeScript / Vite)"]
    API["FastAPI REST API\n(Uvicorn)"]
    ORCH["Orchestrator"]
    A1["Agent 1\nRepository Analysis"]
    A2["Agent 2\nKnowledge Base"]
    A3["Agent 3\nRetrieval"]
    A4["Agent 4\nDocumentation"]
    A5["Agent 5\nDiagram Generation"]
    A6["Agent 6\nReport Assembly"]
    GH["GitHub\n(Public Repos)"]
    TS["Tree-sitter\nParser"]
    EMB["Sentence Transformers\nEmbeddings"]
    FAISS["FAISS\nVector Index"]
    LLM["OpenRouter API\nLLM Provider"]
    SQLite["SQLite\nJob & Metadata DB"]
    DOCS["Generated Documents\nPDF / DOCX / MD"]

    USER -->|"HTTP REST"| API
    API --> ORCH
    API <--> SQLite
    ORCH --> A1
    ORCH --> A2
    ORCH --> A3
    ORCH --> A4
    ORCH --> A5
    ORCH --> A6
    A1 -->|"Clone"| GH
    A1 --> TS
    A2 --> EMB
    A2 --> FAISS
    A3 --> FAISS
    A3 --> EMB
    A4 --> LLM
    A5 --> LLM
    A6 --> DOCS
    DOCS -->|"Download"| USER
```

---

## Component Architecture

```mermaid
flowchart LR
    subgraph Frontend["Frontend (React/TypeScript)"]
        Pages["Pages\nDashboard, Analysis,\nProgress, Overview,\nDoc Generator, Documents,\nPreview, Settings, Health"]
        APIClient["API Client\n(Axios)"]
        Components["Reusable Components\nCards, Forms, Tables,\nToasts, Loaders"]
    end

    subgraph Backend["Backend (FastAPI/Python)"]
        Routes["REST API Routes\n/api/health\n/api/repositories\n/api/jobs\n/api/documents"]
        Services["Services Layer\nRepository, Analysis,\nGeneration, Document"]
        Providers["Providers\nOpenRouter LLM\nEmbedding Provider"]
        subgraph Agents["Multi-Agent Pipeline"]
            RA["Repository\nAnalysis Agent"]
            KBA["Knowledge Base\nAgent"]
            RET["Retrieval\nAgent"]
            DOC["Documentation\nAgent"]
            DIA["Diagram\nAgent"]
            ASM["Report Assembly\nAgent"]
        end
        subgraph RAG["RAG Pipeline"]
            ING["Ingestion\nGitPython"]
            PARSE["Parsing\nTree-sitter"]
            CHUNK["Chunking"]
            EMBED["Embeddings\nsentence-transformers"]
            FIDX["FAISS Index"]
            RETR["Retriever"]
        end
        DocGen["Document Generators\nSRS, SDD, API Ref,\nArch, Deploy, README"]
        Export["Exporters\nPDF, DOCX, Markdown"]
        DB["SQLite\nSQLAlchemy ORM"]
    end

    Pages --> APIClient
    APIClient -->|"HTTP"| Routes
    Routes --> Services
    Services --> Agents
    Agents --> RAG
    Agents --> Providers
    Agents --> DocGen
    DocGen --> Export
    Services --> DB
```

---

## Pipeline Data Flow

```mermaid
sequenceDiagram
    participant U as User (Browser)
    participant API as FastAPI
    participant ORC as Orchestrator
    participant RA as Repo Analysis Agent
    participant KB as Knowledge Base Agent
    participant RET as Retrieval Agent
    participant DOC as Documentation Agent
    participant DIA as Diagram Agent
    participant ASM as Assembly Agent

    U->>API: POST /api/repositories/analyze {url}
    API->>ORC: start_analysis_job(url)
    API-->>U: {job_id, status: "queued"}

    ORC->>RA: analyze(url)
    RA-->>ORC: repo_analysis_report

    ORC->>KB: build_knowledge_base(report)
    KB-->>ORC: {index_id, chunk_count}

    U->>API: POST /api/repositories/{id}/documents {types}
    API->>ORC: start_generation_job(repo_id, types)
    API-->>U: {job_id, status: "generating"}

    loop For each document type
        ORC->>RET: retrieve(doc_type, repo_id)
        RET-->>ORC: evidence_package

        ORC->>DOC: generate(doc_type, evidence)
        DOC-->>ORC: document_sections

        ORC->>DIA: generate_diagrams(evidence)
        DIA-->>ORC: mermaid_diagrams

        ORC->>ASM: assemble(sections, diagrams)
        ASM-->>ORC: final_document
    end

    ORC-->>API: documents_ready
    API-->>U: {documents: [{id, type, formats}]}
    U->>API: GET /api/documents/{id}/download?format=pdf
    API-->>U: File (PDF/DOCX/MD)
```

---

## Database Schema

```mermaid
erDiagram
    REPOSITORY {
        string id PK
        string url
        string name
        string owner
        string clone_path
        string primary_language
        json languages
        json frameworks
        json dependency_manifests
        string status
        datetime created_at
        datetime updated_at
    }

    JOB {
        string id PK
        string type
        string repository_id FK
        string status
        string error_message
        json metadata
        datetime created_at
        datetime updated_at
    }

    DOCUMENT {
        string id PK
        string repository_id FK
        string job_id FK
        string document_type
        string title
        string pdf_path
        string docx_path
        string markdown_path
        string status
        json metadata
        datetime created_at
    }

    KNOWLEDGE_BASE {
        string id PK
        string repository_id FK
        string index_path
        string metadata_path
        int chunk_count
        string embedding_model
        int embedding_dimension
        datetime created_at
    }

    REPOSITORY ||--o{ JOB : "has"
    REPOSITORY ||--o{ DOCUMENT : "has"
    REPOSITORY ||--|| KNOWLEDGE_BASE : "has"
    JOB ||--o{ DOCUMENT : "produces"
```

---

## Technology Stack

| Layer | Technology | Version |
|---|---|---|
| Frontend Framework | React | 18.x |
| Frontend Language | TypeScript | 5.x |
| Frontend Build | Vite | 5.x |
| Frontend Styling | Tailwind CSS | 3.x |
| Frontend Routing | React Router | 6.x |
| HTTP Client | Axios | 1.x |
| Backend Framework | FastAPI | 0.128.5 |
| Backend Server | Uvicorn | 0.40.0 |
| Backend Language | Python | 3.12.10 |
| Data Validation | Pydantic | 2.12.5 |
| ORM | SQLAlchemy | 2.0.46 |
| Database | SQLite | Built-in |
| VCS Integration | GitPython | Latest |
| Code Parsing | tree-sitter | Latest |
| Embeddings | sentence-transformers | 5.2.2 |
| Vector Search | FAISS | 1.13.2 |
| LLM Provider | OpenRouter API | — |
| PDF Export | ReportLab | 5.0.1 |
| DOCX Export | python-docx | 1.2.0 |
| Diagrams | Mermaid + Mermaid.ink | — |

---

## Security Architecture

- API keys stored in server-side `.env` only
- No secrets transmitted to frontend or logged
- GitHub URLs validated and normalized before cloning
- Private/localhost targets blocked
- Repository scripts never executed
- File paths validated to prevent traversal attacks
- Size and time limits on repository processing
- Symlinks handled safely
- Generated file access via controlled download API only

---

## Deployment Architecture (Local)

```mermaid
flowchart LR
    Browser["Browser\nlocalhost:5173"]
    Vite["Vite Dev Server\nlocalhost:5173"]
    FastAPI["FastAPI\nlocalhost:8000"]
    SQLite["SQLite\ndata/docai.db"]
    FAISS_Store["FAISS Indices\nstorage/indices/"]
    Docs["Generated Docs\nstorage/documents/"]
    Repos["Temp Repos\nstorage/repos/"]

    Browser --> Vite
    Vite -->|"Proxy /api"| FastAPI
    FastAPI --> SQLite
    FastAPI --> FAISS_Store
    FastAPI --> Docs
    FastAPI --> Repos
```

---

## Known Limitations

1. Public repositories only (no private repo support in v1)
2. Large repositories (>500MB, >10,000 files) may be rejected
3. OpenRouter free models may have rate limits and availability changes
4. Mermaid.ink rendering requires internet access; diagrams fall back to source only
5. First run downloads the sentence-transformers model (~80MB)
6. Windows path handling may differ from Linux deployment

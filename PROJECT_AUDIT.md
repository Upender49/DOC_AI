# PROJECT AUDIT — DocAI

**Audit Date:** 2026-10-12  
**Auditor:** Antigravity AI Engineering Agent  
**Project State:** Greenfield — no prior source code exists in the workspace

---

## 1. Existing Functionality

**None.** The workspace (`c:\Users\umesh\Documents\DOC_AI`) is empty. There are no existing source files, configuration files, or test files to preserve.

---

## 2. Environment — Pre-installed System Packages

The following packages are already available in the system Python 3.12.10 environment and will be leveraged:

### Python (py 3.12.10 via Windows Python Launcher)

| Package | Version | Status |
|---|---|---|
| fastapi | 0.128.5 | ✅ Ready |
| uvicorn | 0.40.0 | ✅ Ready |
| pydantic | 2.12.5 | ✅ Ready |
| pydantic-settings | 2.12.0 | ✅ Ready |
| langchain | 1.2.9 | ✅ Ready |
| langchain-community | 0.4.1 | ✅ Ready |
| langchain-core | 1.2.9 | ✅ Ready |
| langchain-text-splitters | 1.1.0 | ✅ Ready |
| sentence-transformers | 5.2.2 | ✅ Ready |
| faiss-cpu | 1.13.2 | ✅ Ready |
| python-docx | 1.2.0 | ✅ Ready |
| reportlab | 5.0.1 | ✅ Ready |
| SQLAlchemy | 2.0.46 | ✅ Ready |
| pymongo | 4.16.0 | ✅ Ready |
| numpy | 2.4.2 | ✅ Ready |
| transformers | 5.1.0 | ✅ Ready |
| httpx | 0.28.1 | ✅ Ready |
| aiohttp | 3.13.3 | ✅ Ready |
| requests | 2.32.5 | ✅ Ready |
| docx2pdf | 0.1.8 | ✅ Ready |

### Missing Python Packages (must be installed)

| Package | Purpose | Priority |
|---|---|---|
| GitPython | Repository cloning | **Critical** |
| tree-sitter | Structural parsing | **Critical** |
| tree-sitter-languages | Pre-compiled grammars | **Critical** |
| aiofiles | Async file I/O | High |
| pytest | Testing framework | High |
| pytest-asyncio | Async test support | High |
| python-multipart | Form data support | Medium |

### Node.js (v22.16.0, npm 10.9.2)

Node.js and npm are available for the React/TypeScript frontend.

---

## 3. Missing Functionality

Everything must be built from scratch:

### Backend
- [ ] FastAPI application skeleton
- [ ] Settings/configuration module
- [ ] Logging configuration
- [ ] SQLite database models
- [ ] Repository URL validation
- [ ] GitHub repository cloning (GitPython)
- [ ] File discovery and language detection
- [ ] Tree-sitter structural parsing
- [ ] Code chunking
- [ ] Embedding generation (sentence-transformers)
- [ ] FAISS index creation and persistence
- [ ] OpenRouter LLM provider abstraction
- [ ] Six specialized agents
- [ ] SRS, SDD, API Reference, Architecture, Deployment, README generators
- [ ] Mermaid diagram generation and validation
- [ ] PDF export (ReportLab)
- [ ] DOCX export (python-docx)
- [ ] Markdown export
- [ ] REST API endpoints
- [ ] Background job processing

### Frontend
- [ ] React + TypeScript + Vite + Tailwind project
- [ ] All 9 pages (Dashboard, Analysis, Progress, Overview, etc.)
- [ ] API client layer (Axios)
- [ ] Real-time job status polling
- [ ] Document download functionality

---

## 4. Known Bugs

None (no code to have bugs in). Risks are listed in Section 7.

---

## 5. Dependencies

### Critical External Dependencies
- **OpenRouter API**: Requires `OPENROUTER_API_KEY` in `.env`
- **GitHub**: Public internet access required for repository cloning
- **Mermaid.ink**: Optional external rendering service for diagram images

### Internal Dependencies (build order)
```
Config -> Database -> LLM Provider -> Ingestion -> Parsing -> 
Knowledge Base -> RAG -> Agents -> Document Generation -> API -> Frontend
```

---

## 6. Current Application Startup Process

**Not yet established.** Target startup process:

```bash
# Terminal 1 - Backend
cd backend
py -m uvicorn app.main:app --host 127.0.0.1 --port 8000 --reload

# Terminal 2 - Frontend  
cd frontend
npm run dev
```

---

## 7. Current Architecture

None. Target architecture documented in `ARCHITECTURE.md`.

---

## 8. Risks and Recommended Fixes

| Risk | Severity | Mitigation |
|---|---|---|
| OpenRouter free model availability may change | High | Centralized model config, graceful fallback |
| tree-sitter grammar installation complexity on Windows | High | Use tree-sitter-languages bundle |
| sentence-transformers first-run downloads model | Medium | Pre-download or handle timeout gracefully |
| Large repositories exceed processing limits | Medium | Enforce file/size/time limits |
| Python py launcher vs python | Low | Use py -m prefix consistently |
| Mermaid.ink external service unavailability | Low | Preserve source; graceful fallback |

---

## 9. Recommended Implementation Sequence

Follow IMPLEMENTATION_PLAN.md phases strictly. Do not skip phases.

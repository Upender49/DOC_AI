# TEST PLAN — DocAI

**Version:** 1.0  
**Date:** 2026-10-12

---

## Testing Strategy

Tests are organized into four categories:

| Category | Purpose | LLM Credits |
|---|---|---|
| Unit | Isolated module testing with mocks | None |
| Integration | Pipeline testing with fixture repository | None |
| Provider | Live OpenRouter API testing | Yes — minimal |
| Manual | Browser workflow verification | Yes — real usage |

---

## Test Directory Structure

```
backend/tests/
    unit/
        test_config.py
        test_url_validator.py
        test_file_discovery.py
        test_language_detector.py
        test_tree_sitter_parser.py
        test_chunker.py
        test_embeddings.py
        test_faiss_store.py
        test_retriever.py
        test_openrouter_provider.py
        test_document_generators.py
        test_pdf_exporter.py
        test_docx_exporter.py
        test_markdown_exporter.py
        test_mermaid_validator.py
        test_health_endpoint.py
        test_repository_api.py
        test_document_api.py
    integration/
        test_ingestion_pipeline.py
        test_rag_pipeline.py
        test_agent_orchestrator.py
        test_document_generation.py
    fixtures/
        simple_python_repo/
            README.md
            main.py
            utils.py
            requirements.txt
        simple_js_repo/
            README.md
            index.js
            package.json
```

---

## Unit Tests

### Health Endpoint
- GET /api/health returns 200 with status: healthy
- GET /api/health returns database status
- GET /api/health returns LLM provider status (without exposing key)

### URL Validation
- Valid GitHub HTTPS URL accepted
- Invalid scheme (http://, ssh://) rejected
- Non-GitHub domain rejected
- localhost URL rejected
- Private IP range URL rejected
- URL without .git suffix normalized correctly
- Malformed URL rejected with clear message

### File Discovery
- Source files in standard directories are discovered
- node_modules excluded
- .git excluded
- dist/ excluded
- build/ excluded
- .venv excluded
- Binary files excluded
- Symlinks handled safely
- Configuration files (package.json, requirements.txt) included

### Language Detection
- .py extension maps to Python
- .js maps to JavaScript
- .ts maps to TypeScript
- .java maps to Java
- .go maps to Go
- .cs maps to C#
- package.json detected as npm
- requirements.txt detected as pip
- pyproject.toml detected as pip/poetry
- Unknown extension returns "unknown"

### Tree-sitter Parser
- Python class extracted with name and line range
- Python function extracted with name and line range
- Python import statements extracted
- JavaScript function extracted
- TypeScript interface extracted
- Unsupported language returns graceful fallback
- Syntax errors handled without crashing

### Chunker
- Structural chunks preserve function boundaries
- Text fallback chunks respect max_size
- Chunk overlap is applied correctly
- Empty files produce no chunks
- Very large functions are split at a reasonable boundary

### Embeddings
- Local embedding returns 384-dimension vector
- Batch embedding processes multiple texts
- Empty text raises clear error
- Embedding dimension is consistent across calls

### FAISS Store
- Index created from embeddings
- Index persists to disk
- Index reloads from disk
- Metadata sidecar is created and matches index
- Search returns top-k results with metadata
- Empty index search returns empty list

### Retriever
- Query returns relevant chunks
- Results include source file path
- Results include line range when available
- Top-k limit is respected
- Relevance threshold filters low-quality results
- Empty query raises clear error

### OpenRouter Provider
- Missing API key returns clear error (not stack trace)
- HTTP 429 triggers retry with backoff
- HTTP 401 does not retry
- Timeout raises clear error
- Response parsing handles unexpected format
- API key is not included in error messages or logs
- Fallback model is used when primary fails

### Document Generators
- SRS prompt includes required sections
- SDD prompt includes required sections
- API Reference prompt requests endpoint extraction
- Architecture prompt requests Mermaid diagram
- Deployment prompt requests installation steps
- README prompt requests project overview
- Each generator returns a non-empty string

### PDF Exporter
- Output file is created
- Output file is non-empty
- Output file is a valid PDF (starts with %PDF)
- Title page is included
- Table of contents is included

### DOCX Exporter
- Output file is created
- Output file is non-empty
- Output file is a valid DOCX (valid ZIP structure)
- Headings are formatted correctly

### Markdown Exporter
- Output file is created
- Output file is non-empty
- Output file is valid UTF-8 text

### Mermaid Validator
- Valid flowchart syntax passes validation
- Invalid syntax is detected
- LLM correction is attempted on failure
- Correction retries are bounded (max 3)
- Rendering failure does not raise exception

---

## Integration Tests

### Fixture Repository
The fixture repository is a small Python project located at:
`backend/tests/fixtures/simple_python_repo/`

Contents:
- `README.md` — project overview
- `main.py` — FastAPI app with 2 endpoints
- `utils.py` — utility class
- `requirements.txt` — 3 dependencies

### Ingestion Pipeline Test
1. Point ingestion at fixture directory (skip cloning)
2. Discover files — expect 4 files
3. Detect language — expect Python primary
4. Parse with tree-sitter — expect class and functions extracted
5. Create chunks — expect at least 5 chunks
6. Generate embeddings — expect 384-dim vectors
7. Build FAISS index — expect index created and persisted
8. Reload index — expect same results

### RAG Pipeline Test
1. Load fixture index
2. Query: "What HTTP endpoints are defined?"
3. Expect: chunks from main.py in results
4. Verify: source file path included
5. Verify: line range included

### Agent Orchestrator Test (mocked LLM)
1. Run full pipeline on fixture repository
2. Mock LLM to return structured responses
3. Verify all 6 agents called in order
4. Verify output schemas match expectations

### Document Generation Test (mocked LLM)
1. For each of 6 document types:
   - Generate with mocked LLM
   - Verify non-empty output
   - Verify required sections present
   - Export to PDF, DOCX, Markdown
   - Verify files exist and are non-empty

---

## Live Provider Tests

**Requirements:** OPENROUTER_API_KEY configured in .env

These tests are run separately and are NOT part of the standard CI suite:

```bash
py -m pytest backend/tests/ -m "live" -v
```

Tests:
- LLM provider can ping OpenRouter API
- Model availability check passes
- Small test prompt returns a response
- Token usage is tracked

---

## Failure Scenario Tests

| Scenario | Expected Behavior |
|---|---|
| Invalid GitHub URL | 422 Unprocessable Entity with clear message |
| Repository not found (404) | Job fails with "repository not found" |
| Repository too large | Job fails with size limit message |
| Empty repository | Job completes with "no analyzable files" |
| Missing API key | Clear error, no stack trace |
| Invalid model identifier | Clear error with configuration instructions |
| Rate limit (429) | Retry with backoff, then fail gracefully |
| Provider timeout | Clear timeout error, job marked failed |
| Invalid LLM output | Validation error, section marked incomplete |
| Diagram rendering failure | Mermaid source preserved, no crash |
| PDF generation failure | Error logged, other formats still attempted |
| Invalid download ID | 404 with clear message |
| Path traversal attempt | 400 with "invalid path" |

---

## Frontend Tests

Minimum frontend testing:
- TypeScript type checking passes (`npm run type-check`)
- Production build succeeds (`npm run build`)
- No console errors on page load

Optional:
- Component render tests with React Testing Library

---

## Test Execution Commands

```bash
# Install test dependencies
py -m pip install pytest pytest-asyncio httpx

# Run all unit tests
py -m pytest backend/tests/unit/ -v

# Run all integration tests  
py -m pytest backend/tests/integration/ -v

# Run all non-live tests
py -m pytest backend/tests/ -v --ignore=backend/tests/live/

# Run with coverage
py -m pytest backend/tests/ --cov=backend/app --cov-report=term-missing

# Run frontend type check
cd frontend && npm run type-check

# Run frontend build
cd frontend && npm run build
```

---

## Test Result Tracking

Results are recorded after each phase in IMPLEMENTATION_PLAN.md.

A final test report is included in the README.md under "Testing".

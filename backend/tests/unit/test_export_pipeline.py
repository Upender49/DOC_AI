"""
Unit tests for the DocAI Document Design and Export Pipeline.
Tests Markdown parsing, structured DocumentModel, PDFExporter (ReportLab),
DOCXExporter (python-docx), and ReportAssemblyAgent integration.
"""
import os
import pytest
from pathlib import Path
from unittest.mock import AsyncMock, patch

from app.document_generation.markdown_parser import (
    parse_markdown_to_model,
    DocumentModel,
    HeadingElement,
    ParagraphElement,
    TableElement,
    CodeElement,
    CalloutElement,
    ListElement,
    DiagramElement,
    HRElement,
)
from app.document_generation.pdf_exporter import PDFExporter
from app.document_generation.docx_exporter import DOCXExporter
from app.agents.report_assembly_agent import ReportAssemblyAgent

SAMPLE_MARKDOWN = """# Project Documentation — DocAI Test Suite

| Field | Value |
|-------|-------|
| Repository | [test-org/docai-demo](https://github.com/test-org/docai-demo) |
| Generated | 2026-10-15 12:00 UTC |
| Model | meta-llama/llama-3.3-70b-instruct |
| Tokens Used | 4500 |

---

## 1. Executive Overview

DocAI is an enterprise-grade technical documentation generator designed to convert Git repositories into publication-ready engineering reports. It solves the developer onboarding gap by combining AST syntax parsing with Retrieval-Augmented Generation (RAG).

> ℹ️ **Note:** This documentation was automatically synthesized from repository source code.

### 1.1 Core Architecture Highlights

The platform utilizes a decoupled microservices-inspired design with asynchronous task orchestration:

- High-throughput AST parser using Tree-sitter
- Vector similarity search powered by FAISS
- Multi-agent coordination with specialized prompts
- Publication-quality ReportLab and Word exporters

> ⚠️ **Warning:** API rate limits apply to external LLM providers during peak ingestion workloads.

## 2. Technical Specifications & Endpoints

The following table summarizes the primary HTTP REST endpoints provided by the backend service:

| Method | Endpoint | Description | Auth Required |
|:-------|:---------|:------------|:-------------:|
| `POST` | `/api/repositories` | Ingest repository and trigger indexing | Yes |
| `GET` | `/api/repositories/{id}` | Query ingestion progress & metadata | No |
| `POST` | `/api/repositories/{id}/documents` | Dispatch documentation generation | Yes |
| `GET` | `/api/documents/{id}/download/{fmt}` | Stream generated PDF, DOCX, or MD | No |

### 2.1 Backend Request Lifecycle

Below is the verified route handler implementation demonstrating validation and asynchronous job dispatch:

```python
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from app.schemas.document import GenerateDocumentationRequest

router = APIRouter(prefix="/api/repositories", tags=["documents"])

@router.post("/{repo_id}/documents", status_code=202)
async def create_document(
    repo_id: str,
    payload: GenerateDocumentationRequest,
    bg_tasks: BackgroundTasks,
):
    if not repo_id:
        raise HTTPException(status_code=400, detail="Invalid repository ID")
    job_id = await dispatch_pipeline(repo_id, payload.documentation_mode)
    return {"id": job_id, "status": "queued"}
```

## 3. System Architecture Diagram

```mermaid
flowchart TD
    Client["Web Client UI (Next.js)"] --> API["FastAPI Application"]
    API --> AgentOrch["Multi-Agent Orchestrator"]
    AgentOrch --> Parser["Tree-sitter AST Parser"]
    AgentOrch --> Store["FAISS Vector Store"]
    AgentOrch --> Exporter["ReportLab / DOCX Exporter"]
```

> 💡 **Tip:** Keep vector chunk sizes between 500 and 1500 tokens for optimal retrieval recall.

### 3.1 Data Pipeline Configuration

Key configuration parameters used across all execution environments:

1. `CHUNKING_STRATEGY`: Structural syntax-aware splitting
2. `EMBEDDING_MODEL`: text-embedding-3-small (1536 dims)
3. `SIMILARITY_METRIC`: Normalized cosine distance
4. `REPORT_THEME`: Slate & Royal Blue enterprise palette
"""


class TestMarkdownParser:
    def test_parses_structural_elements(self):
        model = parse_markdown_to_model(
            SAMPLE_MARKDOWN,
            repository_metadata={"name": "docai-demo", "url": "https://github.com/test-org/docai-demo"},
            document_content={"documentation_mode": "general", "model_used": "Llama-3.3"},
        )

        assert isinstance(model, DocumentModel)
        assert "DocAI Test Suite" in model.metadata.title
        assert model.metadata.repository_name == "docai-demo"

        # Check Table of Contents
        assert len(model.table_of_contents) >= 3
        toc_titles = [h.text for h in model.table_of_contents]
        assert any("Executive Overview" in t for t in toc_titles)
        assert any("Technical Specifications" in t for t in toc_titles)

        # Check Element types
        types = [type(e) for e in model.elements]
        assert HeadingElement in types
        assert ParagraphElement in types
        assert TableElement in types
        assert CodeElement in types
        assert CalloutElement in types
        assert ListElement in types
        assert DiagramElement in types

        # Check Callout extraction
        callouts = [e for e in model.elements if isinstance(e, CalloutElement)]
        assert len(callouts) >= 3
        kinds = [c.kind for c in callouts]
        assert "note" in kinds
        assert "warning" in kinds
        assert "tip" in kinds

        # Check Table extraction
        tables = [e for e in model.elements if isinstance(e, TableElement)]
        assert len(tables) >= 1
        endpoint_tbl = tables[0]
        assert endpoint_tbl.headers == ["Method", "Endpoint", "Description", "Auth Required"]
        assert len(endpoint_tbl.rows) == 4
        assert "POST" in endpoint_tbl.rows[0][0]

        # Check Code block
        code_blocks = [e for e in model.elements if isinstance(e, CodeElement)]
        assert len(code_blocks) >= 1
        assert code_blocks[0].language == "python"
        assert "create_document" in code_blocks[0].code

        # Check Mermaid diagram
        diagrams = [e for e in model.elements if isinstance(e, DiagramElement)]
        assert len(diagrams) >= 1
        assert "flowchart TD" in diagrams[0].source


class TestPDFExporter:
    def test_generates_valid_pdf_with_numbered_pages(self, tmp_path):
        from pypdf import PdfReader

        pdf_path = tmp_path / "test_report.pdf"
        model = parse_markdown_to_model(
            SAMPLE_MARKDOWN,
            repository_metadata={"name": "docai-demo", "url": "https://github.com/test-org/docai-demo"},
            document_content={"documentation_mode": "general"},
        )

        exporter = PDFExporter(pdf_path)
        exporter.export(model)

        assert pdf_path.exists()
        assert pdf_path.stat().st_size > 1000

        # Read back with PyPDF to verify structural validity and text
        reader = PdfReader(str(pdf_path))
        assert len(reader.pages) >= 2  # Cover page + at least one content page

        # Cover page text verification
        cover_text = reader.pages[0].extract_text()
        assert "DocAI" in cover_text or "Documentation" in cover_text
        assert "docai-demo" in cover_text

        # Inner pages verification
        full_text = " ".join(page.extract_text() for page in reader.pages)
        assert "Executive Overview" in full_text
        assert "POST" in full_text
        assert "create_document" in full_text


class TestDOCXExporter:
    def test_generates_valid_docx_with_tables_and_code(self, tmp_path):
        from docx import Document as DocxDocument

        docx_path = tmp_path / "test_report.docx"
        model = parse_markdown_to_model(
            SAMPLE_MARKDOWN,
            repository_metadata={"name": "docai-demo", "url": "https://github.com/test-org/docai-demo"},
            document_content={"documentation_mode": "general"},
        )

        exporter = DOCXExporter(docx_path)
        exporter.export(model)

        assert docx_path.exists()
        assert docx_path.stat().st_size > 1000

        # Open docx and check contents
        doc = DocxDocument(str(docx_path))
        assert len(doc.paragraphs) > 10
        assert len(doc.tables) >= 2  # Cover metadata table + endpoints table

        full_doc_text = " ".join(p.text for p in doc.paragraphs)
        assert "Executive Overview" in full_doc_text
        assert "Table of Contents" in full_doc_text


class TestReportAssemblyAgent:
    @pytest.mark.asyncio
    async def test_assemble_and_export_all_formats(self, tmp_path, monkeypatch):
        # Configure output directory to tmp_path
        from app.core.config import Settings
        monkeypatch.setattr(Settings, "get_documents_path", lambda self: tmp_path)

        agent = ReportAssemblyAgent()

        doc_content = {
            "title": "Complete Project Documentation — SampleApp",
            "document_type": "project_documentation",
            "content": SAMPLE_MARKDOWN,
            "warning": None,
            "model_used": "OpenRouter-Llama-3.3",
            "token_usage": {"total_tokens": 3200},
        }
        repo_metadata = {
            "name": "sample-app",
            "url": "https://github.com/org/sample-app",
            "primary_language": "Python",
            "frameworks": ["FastAPI", "SQLAlchemy"],
        }
        diagrams = [
            {
                "title": "Architecture Overview",
                "diagram_type": "architecture",
                "source": "graph TD\nClient --> Server\nServer --> DB",
                "render_url": None,
                "is_valid": True,
            }
        ]

        doc_id = "test-doc-uuid-1234"
        paths = await agent.assemble_and_export(
            document_content=doc_content,
            diagrams=diagrams,
            repository_metadata=repo_metadata,
            output_formats=["markdown", "pdf", "docx"],
            document_id=doc_id,
        )

        assert "markdown" in paths
        assert "pdf" in paths
        assert "docx" in paths

        for fmt, p in paths.items():
            file_path = Path(p)
            assert file_path.exists(), f"{fmt} file does not exist"
            assert file_path.stat().st_size > 0, f"{fmt} file is empty"

    def test_unicode_and_xml_safety(self, tmp_path):
        """Verify that special characters, entities, and Unicode glyphs don't crash ReportLab."""
        tricky_md = """# XML & Unicode Safety — Test “Quotes” & ‘Apostrophes’

Here is text with <generic_types>, & ampersands, and em-dash — plus en-dash – and bullets •.
Mathematical symbols: ∑(x) ≥ 0, and arrows: A → B ⇒ C.

| Symbol | Name | Example |
|:-------|:-----|:--------|
| `<T>` | Generic Type | `List<String>` |
| `&` | Ampersand | `foo & bar` |
| `→` | Right Arrow | `dispatch -> worker` |

```python
# Code with angle brackets and ampersands
def safe_cast[T](val: Any) -> Optional[T]:
    if val is not None and True:
        return val
```

> ⚠️ **Warning:** Be careful with `<script>` tags & raw entities.
"""
        pdf_path = tmp_path / "unicode_test.pdf"
        docx_path = tmp_path / "unicode_test.docx"

        agent = ReportAssemblyAgent()
        agent._export_pdf(tricky_md, "Unicode Test", pdf_path)
        agent._export_docx(tricky_md, "Unicode Test", docx_path)

        assert pdf_path.exists() and pdf_path.stat().st_size > 0
        assert docx_path.exists() and docx_path.stat().st_size > 0

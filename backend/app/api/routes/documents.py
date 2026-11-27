"""API routes for document generation and download."""
import asyncio
import logging
import mimetypes
from pathlib import Path
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks, Query, Body
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session
from app.database.db import get_db
from app.database import sqlite_repository as db_ops
from app.schemas.document import (
    GenerateDocumentationRequest, GenerateDocumentsRequest,
    DocumentResponse, DocumentListResponse,
    DOCUMENT_TYPES, UNIFIED_DOCUMENT_TYPE, DOCUMENTATION_MODES,
)
from app.schemas.job import JobResponse
from app.agents.orchestrator import get_orchestrator
from app.core.config import settings

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api", tags=["documents"])


def _make_download_urls(doc, request_base: str = "") -> dict:
    """Build safe download URL map for a document."""
    urls = {}
    if doc.pdf_path:
        urls["pdf"] = f"/api/documents/{doc.id}/download?format=pdf"
    if doc.docx_path:
        urls["docx"] = f"/api/documents/{doc.id}/download?format=docx"
    if doc.markdown_path:
        urls["markdown"] = f"/api/documents/{doc.id}/download?format=markdown"
    return urls


def _doc_response(doc) -> DocumentResponse:
    resp = DocumentResponse.model_validate(doc)
    resp.download_urls = _make_download_urls(doc)
    if doc.markdown_path:
        try:
            p = Path(doc.markdown_path)
            if p.exists():
                resp.content = p.read_text(encoding="utf-8", errors="replace")
        except Exception:
            pass
    return resp


@router.post("/repositories/{repository_id}/documents", response_model=JobResponse, status_code=202)
async def generate_documents(
    repository_id: str,
    request: GenerateDocumentationRequest = Body(default_factory=GenerateDocumentationRequest),
    background_tasks: BackgroundTasks = BackgroundTasks(),
    db: Session = Depends(get_db),
):
    """
    Start a document generation job for a repository.
    Supports:
    - Mode A: General unified documentation (default)
    - Mode B: Custom prompt unified documentation
    - Legacy multi-document generation (backward compatibility)
    Returns a job_id for polling status.
    """
    repo = db_ops.get_repository(db, repository_id)
    if not repo:
        raise HTTPException(status_code=404, detail=f"Repository '{repository_id}' not found.")

    if repo.status != "ready":
        raise HTTPException(
            status_code=409,
            detail=(
                f"Repository analysis is not complete (status: {repo.status}). "
                "Wait for analysis to finish before generating documents."
            ),
        )

    orchestrator = get_orchestrator()

    # Case 1: Legacy multi-document request with explicit `document_types` list
    if request.document_types:
        valid_types = [t for t in request.document_types if t in DOCUMENT_TYPES]
        if not valid_types:
            raise HTTPException(
                status_code=422,
                detail=f"No valid document types provided. Valid types: {DOCUMENT_TYPES}",
            )
        valid_formats = [f for f in request.output_formats if f in ("pdf", "docx", "markdown")]
        if not valid_formats:
            valid_formats = ["pdf", "docx", "markdown"]

        job = db_ops.create_job(db, "generation", repository_id)
        doc_type_to_id = {}
        for doc_type in valid_types:
            from app.agents.documentation_agent import DOCUMENT_TYPE_TITLES
            title = f"{DOCUMENT_TYPE_TITLES.get(doc_type, doc_type.upper())} — {repo.name}"
            doc = db_ops.create_document(db, repository_id, doc_type, title, job.id)
            doc_type_to_id[doc_type] = doc.id

        background_tasks.add_task(
            orchestrator.run_generation,
            job_id=job.id,
            repository_id=repository_id,
            document_types=valid_types,
            output_formats=valid_formats,
            document_ids=doc_type_to_id,
        )
        return JobResponse.model_validate(job)

    # Case 2: Unified project documentation request (Default and Recommended)
    mode = (request.documentation_mode or "general").lower()
    if mode not in DOCUMENTATION_MODES:
        mode = "general"

    valid_formats = [f for f in request.output_formats if f in ("pdf", "docx", "markdown")]
    if not valid_formats:
        valid_formats = ["pdf", "docx", "markdown"]

    job = db_ops.create_job(db, "generation", repository_id)
    doc_title = f"Project Documentation — {repo.name}"
    doc = db_ops.create_document(
        db,
        repository_id=repository_id,
        document_type=UNIFIED_DOCUMENT_TYPE,
        title=doc_title,
        job_id=job.id,
        documentation_mode=mode,
        custom_prompt=request.custom_prompt,
    )

    background_tasks.add_task(
        orchestrator.run_unified_generation,
        job_id=job.id,
        repository_id=repository_id,
        document_id=doc.id,
        documentation_mode=mode,
        custom_prompt=request.custom_prompt,
        output_formats=valid_formats,
    )

    logger.info(
        "Unified generation job %s created: mode=%s doc_id=%s",
        job.id, mode, doc.id
    )
    return JobResponse.model_validate(job)


@router.get("/documents", response_model=DocumentListResponse)
async def list_documents(
    skip: int = 0,
    limit: int = 50,
    db: Session = Depends(get_db),
):
    """List all generated documents."""
    docs = db_ops.list_documents(db, skip=skip, limit=limit)
    total = db_ops.count_documents(db)
    return DocumentListResponse(
        documents=[_doc_response(d) for d in docs],
        total=total,
    )


@router.get("/repositories/{repository_id}/documents", response_model=DocumentListResponse)
async def list_repository_documents(
    repository_id: str,
    db: Session = Depends(get_db),
):
    """List all documents for a specific repository."""
    repo = db_ops.get_repository(db, repository_id)
    if not repo:
        raise HTTPException(status_code=404, detail=f"Repository '{repository_id}' not found.")

    docs = db_ops.list_documents_for_repository(db, repository_id)
    return DocumentListResponse(
        documents=[_doc_response(d) for d in docs],
        total=len(docs),
    )


@router.get("/documents/{document_id}", response_model=DocumentResponse)
async def get_document(
    document_id: str,
    db: Session = Depends(get_db),
):
    """Get a specific document by ID."""
    doc = db_ops.get_document(db, document_id)
    if not doc:
        raise HTTPException(status_code=404, detail=f"Document '{document_id}' not found.")
    return _doc_response(doc)


@router.get("/documents/{document_id}/download")
async def download_document(
    document_id: str,
    format: str = Query("pdf", description="Output format: pdf, docx, or markdown"),
    db: Session = Depends(get_db),
):
    """
    Download a generated document.
    Returns the actual file — not an HTML preview.
    """
    doc = db_ops.get_document(db, document_id)
    if not doc:
        raise HTTPException(status_code=404, detail=f"Document '{document_id}' not found.")

    if doc.status != "completed":
        raise HTTPException(
            status_code=409,
            detail=f"Document is not ready for download (status: {doc.status}).",
        )

    # Select the correct file path
    format = format.lower()
    if format == "pdf":
        file_path = doc.pdf_path
        media_type = "application/pdf"
    elif format == "docx":
        file_path = doc.docx_path
        media_type = "application/vnd.openxmlformats-officedocument.wordprocessingml.document"
    elif format in ("markdown", "md"):
        file_path = doc.markdown_path
        media_type = "text/markdown"
    else:
        raise HTTPException(status_code=422, detail=f"Unsupported format: '{format}'.")

    if not file_path:
        raise HTTPException(
            status_code=404,
            detail=f"Format '{format}' was not generated for this document.",
        )

    # Security: validate the path is within approved documents directory
    documents_base = settings.get_documents_path().resolve()
    file_path_obj = Path(file_path).resolve()

    if not str(file_path_obj).startswith(str(documents_base)):
        logger.error(
            "Path traversal attempt detected: requested=%s base=%s",
            file_path_obj, documents_base
        )
        raise HTTPException(status_code=400, detail="Invalid file path.")

    if not file_path_obj.exists():
        raise HTTPException(
            status_code=404,
            detail=f"Document file not found on disk. It may have been cleaned up.",
        )

    if file_path_obj.stat().st_size == 0:
        raise HTTPException(status_code=500, detail="Document file is empty.")

    ext = "md" if format in ("markdown", "md") else format
    filename = f"{doc.document_type}_{doc.repository_id[:8]}.{ext}"
    return FileResponse(
        path=str(file_path_obj),
        media_type=media_type,
        filename=filename,
    )

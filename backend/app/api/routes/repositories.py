"""API routes for repository management and analysis."""
import asyncio
import logging
from typing import List, Optional
from fastapi import APIRouter, Depends, HTTPException, BackgroundTasks
from sqlalchemy.orm import Session
from app.database.db import get_db
from app.database import sqlite_repository as db_ops
from app.schemas.repository import (
    AnalyzeRepositoryRequest, RepositoryResponse, RepositoryListResponse
)
from app.schemas.job import JobResponse
from app.ingestion.repository_validator import validate_github_url
from app.agents.orchestrator import get_orchestrator
from app.core.exceptions import InvalidRepositoryURLError

logger = logging.getLogger(__name__)
router = APIRouter(prefix="/api/repositories", tags=["repositories"])


@router.post("/analyze", response_model=JobResponse, status_code=202)
async def analyze_repository(
    request: AnalyzeRepositoryRequest,
    background_tasks: BackgroundTasks,
    db: Session = Depends(get_db),
):
    """
    Start a repository analysis job.
    Returns a job_id for polling status.
    """
    # Validate URL (double validation — Pydantic + explicit check)
    try:
        normalized_url = validate_github_url(request.url)
    except InvalidRepositoryURLError as exc:
        raise HTTPException(status_code=422, detail=str(exc))

    # Check if this repository was already analyzed
    existing_repo = db_ops.get_repository_by_url(db, normalized_url)
    if existing_repo and existing_repo.status == "ready":
        # Return existing job
        existing_jobs = db_ops.list_jobs_for_repository(db, existing_repo.id)
        completed_jobs = [j for j in existing_jobs if j.status == "completed"]
        if completed_jobs:
            return completed_jobs[0]

    # Parse repo name from URL
    parts = normalized_url.rstrip("/").split("/")
    repo_name = parts[-1] if parts else "unknown"
    owner = parts[-2] if len(parts) >= 2 else None

    # Create or reuse repository record
    if existing_repo:
        repo = existing_repo
        db_ops.update_repository(db, repo.id, status="pending", error_message=None)
    else:
        repo = db_ops.create_repository(db, normalized_url, repo_name, owner)

    # Create analysis job
    job = db_ops.create_job(db, "analysis", repo.id)

    # Run pipeline in background
    orchestrator = get_orchestrator()
    background_tasks.add_task(
        orchestrator.run_analysis,
        job.id,
        repo.id,
        normalized_url,
    )

    logger.info("Analysis job %s created for repository %s", job.id, normalized_url)
    return job


@router.get("", response_model=RepositoryListResponse)
async def list_repositories(
    skip: int = 0,
    limit: int = 20,
    db: Session = Depends(get_db),
):
    """List all analyzed repositories."""
    repos = db_ops.list_repositories(db, skip=skip, limit=limit)
    total = db_ops.count_repositories(db)
    return RepositoryListResponse(
        repositories=[RepositoryResponse.model_validate(r) for r in repos],
        total=total,
        skip=skip,
        limit=limit,
    )


@router.get("/{repository_id}", response_model=RepositoryResponse)
async def get_repository(
    repository_id: str,
    db: Session = Depends(get_db),
):
    """Get a specific repository by ID."""
    repo = db_ops.get_repository(db, repository_id)
    if not repo:
        raise HTTPException(status_code=404, detail=f"Repository '{repository_id}' not found.")
    return RepositoryResponse.model_validate(repo)


@router.delete("/{repository_id}", status_code=204)
async def delete_repository(
    repository_id: str,
    db: Session = Depends(get_db),
):
    """Delete a repository and all associated data."""
    repo = db_ops.get_repository(db, repository_id)
    if not repo:
        raise HTTPException(status_code=404, detail=f"Repository '{repository_id}' not found.")

    # Clean up cloned repository directory
    if repo.clone_path:
        from app.ingestion.github_client import cleanup_repository
        from pathlib import Path
        try:
            cleanup_repository(Path(repo.clone_path))
        except Exception as exc:
            logger.warning("Failed to cleanup repo directory: %s", exc)

    deleted = db_ops.delete_repository(db, repository_id)
    if not deleted:
        raise HTTPException(status_code=500, detail="Failed to delete repository.")

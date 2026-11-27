"""DocAI Pydantic Schemas — Repository"""
from typing import Optional, List, Dict, Any
from datetime import datetime
from pydantic import BaseModel, HttpUrl, field_validator
import re


GITHUB_URL_PATTERN = re.compile(
    r'^https://github\.com/[A-Za-z0-9_.\-]+/[A-Za-z0-9_.\-]+(/.*)?$'
)


class AnalyzeRepositoryRequest(BaseModel):
    """Request body for starting a repository analysis."""
    url: str

    @field_validator("url")
    @classmethod
    def validate_github_url(cls, v: str) -> str:
        v = v.strip().rstrip("/")
        if not v.startswith("https://github.com/"):
            raise ValueError(
                "Only public GitHub HTTPS URLs are supported. "
                "Example: https://github.com/owner/repository"
            )
        if not GITHUB_URL_PATTERN.match(v):
            raise ValueError(
                "Invalid GitHub repository URL format. "
                "Expected: https://github.com/owner/repository"
            )
        return v


class RepositoryResponse(BaseModel):
    """API response for a repository."""
    id: str
    url: str
    name: str
    owner: Optional[str] = None
    description: Optional[str] = None
    primary_language: Optional[str] = None
    languages: Optional[Dict[str, Any]] = None
    frameworks: Optional[List[str]] = None
    dependency_manifests: Optional[List[str]] = None
    entry_points: Optional[List[str]] = None
    api_routes: Optional[List[Dict[str, Any]]] = None
    file_count: int = 0
    total_size_bytes: int = 0
    status: str
    error_message: Optional[str] = None
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class RepositoryListResponse(BaseModel):
    """Paginated list of repositories."""
    repositories: List[RepositoryResponse]
    total: int
    skip: int
    limit: int

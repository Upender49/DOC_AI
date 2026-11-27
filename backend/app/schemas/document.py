"""DocAI Pydantic Schemas — Document"""
from typing import Optional, List, Dict, Any
from datetime import datetime
from pydantic import BaseModel, Field


# Legacy types kept for backward compat with old DB records
LEGACY_DOCUMENT_TYPES = ["srs", "sdd", "api_reference", "architecture", "deployment", "readme"]

# New unified type
UNIFIED_DOCUMENT_TYPE = "project_documentation"

# All valid types
DOCUMENT_TYPES = LEGACY_DOCUMENT_TYPES + [UNIFIED_DOCUMENT_TYPE]

# Valid documentation modes
DOCUMENTATION_MODES = ["general", "custom"]


class GenerateDocumentationRequest(BaseModel):
    """Request to generate unified project documentation."""
    documentation_mode: Optional[str] = Field(
        default="general",
        description="'general' for automatic documentation or 'custom' for user-directed"
    )
    custom_prompt: Optional[str] = Field(
        default=None,
        description="Custom instructions for documentation generation (only used when mode='custom')"
    )
    output_formats: List[str] = Field(
        default=["pdf", "docx", "markdown"],
        description="Output formats to generate"
    )
    document_types: Optional[List[str]] = Field(
        default=None,
        description="Legacy multi-document types list (kept for backwards compatibility)"
    )


# Keep old request class for backward compatibility but mark as deprecated
class GenerateDocumentsRequest(BaseModel):
    """DEPRECATED: Use GenerateDocumentationRequest instead."""
    document_types: List[str] = []
    output_formats: List[str] = ["pdf", "docx", "markdown"]

    @property
    def valid_types(self) -> List[str]:
        return [t for t in self.document_types if t in DOCUMENT_TYPES]


class DocumentResponse(BaseModel):
    """API response for a generated document."""
    id: str
    repository_id: str
    job_id: Optional[str] = None
    document_type: str
    title: str
    documentation_mode: Optional[str] = None
    custom_prompt: Optional[str] = None
    pdf_path: Optional[str] = None
    docx_path: Optional[str] = None
    markdown_path: Optional[str] = None
    status: str
    error_message: Optional[str] = None
    page_count: Optional[int] = None
    word_count: Optional[int] = None
    created_at: datetime
    updated_at: datetime
    # Computed download URLs (set by API layer)
    download_urls: Optional[Dict[str, str]] = None
    # In-memory or file content for preview
    content: Optional[str] = None

    model_config = {"from_attributes": True}


class DocumentListResponse(BaseModel):
    """List of generated documents."""
    documents: List[DocumentResponse]
    total: int

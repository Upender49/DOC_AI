"""DocAI Pydantic Schemas — Job"""
from typing import Optional, Dict, Any
from datetime import datetime
from pydantic import BaseModel


class JobResponse(BaseModel):
    """API response for a background job."""
    id: str
    repository_id: Optional[str] = None
    job_type: str
    status: str
    progress_message: Optional[str] = None
    error_message: Optional[str] = None
    result_data: Optional[Dict[str, Any]] = None
    created_at: datetime
    updated_at: datetime
    completed_at: Optional[datetime] = None

    model_config = {"from_attributes": True}

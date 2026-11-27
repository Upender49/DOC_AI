"""Health check endpoint"""
from datetime import datetime, timezone
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from sqlalchemy import text
from app.core.config import settings
from app.database.db import get_db

router = APIRouter(prefix="/api", tags=["health"])


@router.get("/health")
async def health_check(db: Session = Depends(get_db)):
    """
    Application health check.
    Returns status of the API, database, and LLM provider configuration.
    Does NOT expose API keys.
    """
    # Check database connectivity
    db_status = "healthy"
    try:
        db.execute(text("SELECT 1"))
    except Exception as exc:
        db_status = f"unhealthy: {type(exc).__name__}"

    # Check LLM provider configuration (without exposing the key)
    llm_configured = settings.is_llm_configured()
    llm_status = "configured" if llm_configured else "not configured — add OPENROUTER_API_KEY to .env"

    return {
        "status": "healthy",
        "timestamp": datetime.now(timezone.utc).isoformat(),
        "version": "1.0.0",
        "service": "DocAI API",
        "components": {
            "database": db_status,
            "llm_provider": {
                "status": llm_status,
                "model": settings.openrouter_model if llm_configured else None,
            },
            "embedding_provider": settings.embedding_provider,
        },
    }

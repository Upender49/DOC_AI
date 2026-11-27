"""
DocAI FastAPI Application Entry Point
"""
import os
import logging
from contextlib import asynccontextmanager
from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

from app.core.config import settings
from app.core.logging_config import configure_logging
from app.core.exceptions import DocAIError
from app.database.db import init_database

# Configure logging before anything else
configure_logging()
logger = logging.getLogger(__name__)


@asynccontextmanager
async def lifespan(app: FastAPI):
    """Application startup and shutdown lifecycle."""
    # Startup
    logger.info("DocAI API starting up...")

    # Ensure required directories exist
    os.makedirs("data", exist_ok=True)
    os.makedirs(settings.repos_path, exist_ok=True)
    os.makedirs(settings.indices_path, exist_ok=True)
    os.makedirs(settings.documents_path, exist_ok=True)

    # Initialize database
    try:
        init_database()
        logger.info("Database initialized: %s", settings.database_url)
    except Exception as exc:
        logger.error("Database initialization failed: %s", exc)
        raise

    if not settings.is_llm_configured():
        logger.warning(
            "OpenRouter API key is not configured. "
            "Document generation will produce placeholder content. "
            "Add OPENROUTER_API_KEY to .env to enable real LLM generation."
        )

    logger.info("DocAI API ready on http://%s:%d", settings.backend_host, settings.backend_port)
    yield

    # Shutdown
    logger.info("DocAI API shutting down...")


# Create FastAPI application
app = FastAPI(
    title="DocAI API",
    description="Intelligent Repository Documentation Generator using Multi-Agent LLM Pipelines",
    version="1.0.0",
    docs_url="/api/docs",
    redoc_url="/api/redoc",
    openapi_url="/api/openapi.json",
    lifespan=lifespan,
)

# CORS — allow the frontend dev server
app.add_middleware(
    CORSMiddleware,
    allow_origins=[
        settings.frontend_url,
        "http://localhost:5173",
        "http://127.0.0.1:5173",
        "http://localhost:3000",
    ],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)


# ------------------------------------------------------------------ #
# Global exception handlers
# ------------------------------------------------------------------ #

@app.exception_handler(DocAIError)
async def docai_error_handler(request: Request, exc: DocAIError):
    """Handle all DocAI domain errors with a consistent JSON response."""
    logger.warning("DocAI error on %s %s: %s", request.method, request.url.path, exc.message)
    return JSONResponse(
        status_code=400,
        content={"error": exc.message, "detail": exc.details},
    )


@app.exception_handler(Exception)
async def generic_error_handler(request: Request, exc: Exception):
    """Handle unexpected errors — never expose internal details."""
    logger.error(
        "Unexpected error on %s %s: %s",
        request.method, request.url.path, exc, exc_info=True
    )
    return JSONResponse(
        status_code=500,
        content={"error": "An unexpected error occurred. Check server logs for details."},
    )


# ------------------------------------------------------------------ #
# Register routes
# ------------------------------------------------------------------ #

from app.api.routes.health import router as health_router
from app.api.routes.repositories import router as repositories_router
from app.api.routes.jobs import router as jobs_router
from app.api.routes.documents import router as documents_router

app.include_router(health_router)
app.include_router(repositories_router)
app.include_router(jobs_router)
app.include_router(documents_router)


@app.get("/")
async def root():
    return {
        "service": "DocAI API",
        "version": "1.0.0",
        "docs": "/api/docs",
        "health": "/api/health",
    }

"""DocAI Application Configuration"""
import os
from pathlib import Path
from typing import Optional
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    """Central application settings loaded from environment variables."""

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        case_sensitive=False,
    )

    # ------------------------------------------------------------------ #
    # OpenRouter LLM Provider
    # ------------------------------------------------------------------ #
    openrouter_api_key: Optional[str] = None
    openrouter_base_url: str = "https://openrouter.ai/api/v1"
    openrouter_model: str = "openrouter/free"
    openrouter_fallback_model: Optional[str] = "nvidia/nemotron-3-nano-omni-30b-a3b-reasoning:free"
    openrouter_site_url: str = "http://localhost:5173"
    openrouter_app_name: str = "DocAI"

    # ------------------------------------------------------------------ #
    # Embeddings
    # ------------------------------------------------------------------ #
    embedding_provider: str = "local"
    embedding_model: str = "sentence-transformers/all-MiniLM-L6-v2"
    embedding_dimension: int = 384

    # ------------------------------------------------------------------ #
    # Database
    # ------------------------------------------------------------------ #
    database_url: str = "sqlite:///./data/docai.db"
    mongodb_uri: Optional[str] = None
    mongodb_database: str = "docai"

    # ------------------------------------------------------------------ #
    # Server
    # ------------------------------------------------------------------ #
    backend_host: str = "127.0.0.1"
    backend_port: int = 8000
    frontend_url: str = "http://localhost:5173"

    # ------------------------------------------------------------------ #
    # Resource Limits
    # ------------------------------------------------------------------ #
    max_repo_size_mb: int = 500
    max_files_per_repo: int = 10000
    max_processing_time_seconds: int = 600
    max_tokens_per_request: int = 12288
    retrieval_top_k: int = 10
    retrieval_relevance_threshold: float = 0.3
    chunk_max_size: int = 1500
    chunk_overlap: int = 200
    max_diagram_retries: int = 3
    llm_timeout_seconds: int = 180
    llm_max_retries: int = 3

    # ------------------------------------------------------------------ #
    # Storage Paths
    # ------------------------------------------------------------------ #
    storage_base_path: str = "./storage"
    repos_path: str = "./storage/repos"
    indices_path: str = "./storage/indices"
    documents_path: str = "./storage/documents"

    # ------------------------------------------------------------------ #
    # Logging
    # ------------------------------------------------------------------ #
    debug: bool = False
    log_level: str = "INFO"

    # ------------------------------------------------------------------ #
    # Derived helpers
    # ------------------------------------------------------------------ #
    def is_llm_configured(self) -> bool:
        """Return True if an OpenRouter API key is configured."""
        return bool(self.openrouter_api_key and
                    self.openrouter_api_key != "your_openrouter_api_key_here")

    def get_storage_path(self, sub: str) -> Path:
        """Return an absolute Path for a storage sub-directory."""
        base = Path(self.storage_base_path)
        p = base / sub
        p.mkdir(parents=True, exist_ok=True)
        return p

    def get_repos_path(self) -> Path:
        return Path(self.repos_path)

    def get_indices_path(self) -> Path:
        return Path(self.indices_path)

    def get_documents_path(self) -> Path:
        return Path(self.documents_path)


# Singleton — import this everywhere
settings = Settings()

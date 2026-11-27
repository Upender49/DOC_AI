"""
conftest.py — Shared pytest fixtures for DocAI backend tests
"""
import os
import sys
import pytest
from pathlib import Path
from fastapi.testclient import TestClient

# Ensure backend/app is importable
sys.path.insert(0, str(Path(__file__).parent.parent))

# Use in-memory SQLite for tests
os.environ.setdefault("DATABASE_URL", "sqlite:///:memory:")
os.environ.setdefault("STORAGE_BASE_PATH", "./test_storage")
os.environ.setdefault("REPOS_PATH", "./test_storage/repos")
os.environ.setdefault("INDICES_PATH", "./test_storage/indices")
os.environ.setdefault("DOCUMENTS_PATH", "./test_storage/documents")


@pytest.fixture(scope="session")
def fixture_repo_path() -> Path:
    """Path to the simple fixture repository."""
    return Path(__file__).parent / "fixtures" / "simple_python_repo"


@pytest.fixture(scope="session")
def test_client():
    """FastAPI test client."""
    from app.main import app
    from app.database.db import init_database
    init_database()
    with TestClient(app) as client:
        yield client

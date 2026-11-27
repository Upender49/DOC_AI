"""Integration test validating the full repository ingestion and RAG pipeline using a local fixture repo."""
import pytest
from pathlib import Path
from app.agents.repository_analysis_agent import RepositoryAnalysisReport
from app.agents.knowledge_base_agent import KnowledgeBaseAgent
from app.rag.retriever import Retriever
from app.ingestion.file_discovery import discover_files
from app.ingestion.language_detector import (
    count_languages, detect_primary_language, detect_manifests, detect_frameworks, detect_entry_points
)

@pytest.mark.integration
@pytest.mark.asyncio
async def test_end_to_end_local_ingestion_and_retrieval(fixture_repo_path: Path):
    repo_id = "test-fixture-repo-001"
    discovered_files = discover_files(fixture_repo_path)
    assert len(discovered_files) >= 3

    language_counts = count_languages(discovered_files)
    primary_language = detect_primary_language(discovered_files)
    manifests = detect_manifests(fixture_repo_path)
    frameworks = detect_frameworks(fixture_repo_path, discovered_files)
    entry_points = detect_entry_points(fixture_repo_path, discovered_files)

    assert primary_language == "Python"
    assert "requirements.txt" in manifests
    assert "FastAPI" in frameworks

    source_files_rel = [str(f.relative_to(fixture_repo_path)) for f in discovered_files]
    total_size = sum(f.stat().st_size for f in discovered_files)

    report = RepositoryAnalysisReport(
        repository_id=repo_id,
        url="https://github.com/mock/fixture-repo",
        name="fixture-repo",
        owner="mock",
        clone_path=str(fixture_repo_path),
        primary_language=primary_language,
        languages=language_counts,
        frameworks=frameworks,
        dependency_manifests=manifests,
        entry_points=entry_points,
        source_files=source_files_rel,
        file_count=len(discovered_files),
        total_size_bytes=total_size,
    )

    kb_agent = KnowledgeBaseAgent()
    kb_res = await kb_agent.build(report)

    assert kb_res["chunk_count"] > 0
    assert kb_res["embedding_dimension"] == 384

    retriever = Retriever(repo_id)
    results = retriever.retrieve("health check status endpoint", top_k=5)
    assert len(results) > 0
    assert any("main.py" in r.file_path or "utils.py" in r.file_path for r in results)

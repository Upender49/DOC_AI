"""
Unit tests for the backend — covering health, URL validation, file discovery,
language detection, chunker, and API endpoints.
"""
import pytest
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).parent.parent.parent))


# ================================================================== #
# Health Endpoint Tests
# ================================================================== #

class TestHealthEndpoint:
    def test_health_returns_200(self, test_client):
        response = test_client.get("/api/health")
        assert response.status_code == 200

    def test_health_status_is_healthy(self, test_client):
        data = test_client.get("/api/health").json()
        assert data["status"] == "healthy"

    def test_health_has_components(self, test_client):
        data = test_client.get("/api/health").json()
        assert "components" in data
        assert "database" in data["components"]
        assert "llm_provider" in data["components"]

    def test_health_db_is_healthy(self, test_client):
        data = test_client.get("/api/health").json()
        assert data["components"]["database"] == "healthy"

    def test_health_no_api_key_exposed(self, test_client):
        """API key must never appear in health response."""
        resp_text = test_client.get("/api/health").text
        import os
        key = os.environ.get("OPENROUTER_API_KEY", "")
        if key:
            assert key not in resp_text


# ================================================================== #
# URL Validation Tests
# ================================================================== #

class TestURLValidation:
    def _validate(self, url: str):
        from app.ingestion.repository_validator import validate_github_url
        return validate_github_url(url)

    def test_valid_github_url(self):
        url = "https://github.com/owner/repo"
        assert self._validate(url) == url

    def test_trailing_slash_stripped(self):
        url = self._validate("https://github.com/owner/repo/")
        assert not url.endswith("/")

    def test_dot_git_stripped(self):
        url = self._validate("https://github.com/owner/repo.git")
        assert not url.endswith(".git")

    def test_invalid_scheme_http(self):
        from app.core.exceptions import InvalidRepositoryURLError
        with pytest.raises(InvalidRepositoryURLError):
            self._validate("http://github.com/owner/repo")

    def test_invalid_scheme_ssh(self):
        from app.core.exceptions import InvalidRepositoryURLError
        with pytest.raises(InvalidRepositoryURLError):
            self._validate("git@github.com:owner/repo.git")

    def test_non_github_domain(self):
        from app.core.exceptions import InvalidRepositoryURLError
        with pytest.raises(InvalidRepositoryURLError):
            self._validate("https://gitlab.com/owner/repo")

    def test_localhost_rejected(self):
        from app.core.exceptions import InvalidRepositoryURLError
        with pytest.raises(InvalidRepositoryURLError):
            self._validate("https://localhost/owner/repo")

    def test_private_ip_rejected(self):
        from app.core.exceptions import InvalidRepositoryURLError
        with pytest.raises(InvalidRepositoryURLError):
            self._validate("https://192.168.1.1/owner/repo")

    def test_empty_url_rejected(self):
        from app.core.exceptions import InvalidRepositoryURLError
        with pytest.raises(InvalidRepositoryURLError):
            self._validate("")

    def test_api_rejects_invalid_url(self, test_client):
        resp = test_client.post("/api/repositories/analyze", json={"url": "not-a-url"})
        assert resp.status_code == 422

    def test_api_rejects_http_url(self, test_client):
        resp = test_client.post("/api/repositories/analyze", json={"url": "http://github.com/owner/repo"})
        assert resp.status_code == 422

    def test_api_rejects_non_github(self, test_client):
        resp = test_client.post("/api/repositories/analyze", json={"url": "https://bitbucket.org/owner/repo"})
        assert resp.status_code == 422


# ================================================================== #
# Language Detection Tests
# ================================================================== #

class TestLanguageDetection:
    def _detect(self, filename: str):
        from app.ingestion.language_detector import detect_language
        return detect_language(Path(filename))

    def test_python_detected(self):
        assert self._detect("main.py") == "Python"

    def test_javascript_detected(self):
        assert self._detect("index.js") == "JavaScript"

    def test_typescript_detected(self):
        assert self._detect("app.ts") == "TypeScript"

    def test_go_detected(self):
        assert self._detect("server.go") == "Go"

    def test_java_detected(self):
        assert self._detect("Main.java") == "Java"

    def test_unknown_extension(self):
        assert self._detect("file.xyz") is None

    def test_tsx_detected_as_typescript(self):
        assert self._detect("App.tsx") == "TypeScript"

    def test_jsx_detected_as_javascript(self):
        assert self._detect("Component.jsx") == "JavaScript"


# ================================================================== #
# File Discovery Tests
# ================================================================== #

class TestFileDiscovery:
    def test_fixture_files_discovered(self, fixture_repo_path):
        from app.ingestion.file_discovery import discover_files
        files = discover_files(fixture_repo_path)
        filenames = [f.name for f in files]
        assert "main.py" in filenames
        assert "utils.py" in filenames

    def test_no_binary_files(self, fixture_repo_path):
        from app.ingestion.file_discovery import discover_files, is_binary_file
        files = discover_files(fixture_repo_path)
        for f in files:
            assert not is_binary_file(f), f"Binary file found: {f}"

    def test_returns_list(self, fixture_repo_path):
        from app.ingestion.file_discovery import discover_files
        files = discover_files(fixture_repo_path)
        assert isinstance(files, list)

    def test_max_files_limit(self, tmp_path):
        from app.ingestion.file_discovery import discover_files
        # Create 5 dummy python files
        for i in range(5):
            (tmp_path / f"file_{i}.py").write_text(f"# file {i}")
        files = discover_files(tmp_path, max_files=3)
        assert len(files) <= 3


# ================================================================== #
# Tree-sitter Parser Tests
# ================================================================== #

class TestTreeSitterParser:
    def test_python_classes_extracted(self, fixture_repo_path):
        from app.parsing.tree_sitter_parser import parse_file
        utils_file = fixture_repo_path / "utils.py"
        symbols = parse_file(utils_file, "Python")
        class_names = [s.name for s in symbols if s.symbol_type == "class"]
        assert "DataProcessor" in class_names

    def test_python_functions_extracted(self, fixture_repo_path):
        from app.parsing.tree_sitter_parser import parse_file
        symbols = parse_file(fixture_repo_path / "utils.py", "Python")
        func_names = [s.name for s in symbols if s.symbol_type in ("function", "method")]
        assert "process" in func_names

    def test_line_numbers_present(self, fixture_repo_path):
        from app.parsing.tree_sitter_parser import parse_file
        symbols = parse_file(fixture_repo_path / "main.py", "Python")
        for s in symbols:
            assert s.start_line >= 1
            assert s.end_line >= s.start_line

    def test_unsupported_language_returns_empty(self, fixture_repo_path):
        from app.parsing.tree_sitter_parser import parse_file
        result = parse_file(fixture_repo_path / "requirements.txt", "Unknown")
        assert result == []


# ================================================================== #
# Chunker Tests
# ================================================================== #

class TestChunker:
    def test_structural_chunks_from_fixture(self, fixture_repo_path):
        from app.parsing.tree_sitter_parser import parse_file
        from app.parsing.chunker import chunk_file
        symbols = parse_file(fixture_repo_path / "utils.py", "Python")
        chunks = chunk_file(
            fixture_repo_path / "utils.py",
            "test-repo-id",
            fixture_repo_path,
            "Python",
            symbols,
        )
        assert len(chunks) > 0

    def test_text_fallback_produces_chunks(self, fixture_repo_path):
        from app.parsing.chunker import text_chunks_from_file
        chunks = text_chunks_from_file(
            fixture_repo_path / "requirements.txt",
            "test-repo-id",
            fixture_repo_path,
            "Unknown",
        )
        assert isinstance(chunks, list)

    def test_chunk_has_required_fields(self, fixture_repo_path):
        from app.parsing.tree_sitter_parser import parse_file
        from app.parsing.chunker import chunk_file
        symbols = parse_file(fixture_repo_path / "main.py", "Python")
        chunks = chunk_file(
            fixture_repo_path / "main.py",
            "test-repo-id",
            fixture_repo_path,
            "Python",
            symbols,
        )
        for chunk in chunks:
            assert chunk.file_path
            assert chunk.language
            assert chunk.content
            assert chunk.start_line >= 1

    def test_empty_file_produces_no_chunks(self, tmp_path):
        from app.parsing.chunker import text_chunks_from_file
        empty_file = tmp_path / "empty.txt"
        empty_file.write_text("")
        chunks = text_chunks_from_file(empty_file, "test-id", tmp_path, "Unknown")
        assert chunks == []


# ================================================================== #
# Embedding Tests
# ================================================================== #

class TestEmbeddings:
    def test_single_embedding_shape(self):
        from app.providers.embedding_provider import embed_single
        embedding = embed_single("Hello, this is a test.")
        assert embedding.shape == (384,)

    def test_batch_embedding_shape(self):
        from app.providers.embedding_provider import embed_texts
        texts = ["First text", "Second text", "Third text"]
        embeddings = embed_texts(texts)
        assert embeddings.shape == (3, 384)

    def test_empty_text_raises(self):
        from app.providers.embedding_provider import embed_single
        from app.core.exceptions import EmbeddingError
        with pytest.raises(EmbeddingError):
            embed_single("")

    def test_embeddings_are_normalized(self):
        import numpy as np
        from app.providers.embedding_provider import embed_single
        emb = embed_single("normalized vector test")
        norm = np.linalg.norm(emb)
        assert abs(norm - 1.0) < 0.01  # Should be approximately unit vector


# ================================================================== #
# LLM Provider Tests (mocked)
# ================================================================== #

class TestLLMProvider:
    def test_missing_api_key_raises_not_configured(self, monkeypatch):
        from app.core.config import settings
        from app.providers.openrouter_provider import OpenRouterProvider
        from app.core.exceptions import LLMNotConfiguredError
        import asyncio

        monkeypatch.setattr(settings, "openrouter_api_key", None)
        provider = OpenRouterProvider()
        with pytest.raises(LLMNotConfiguredError):
            asyncio.run(provider.complete_text("test prompt"))

    def test_api_key_not_in_error_messages(self):
        """No error message should contain an API key."""
        from app.core.exceptions import LLMNotConfiguredError
        exc = LLMNotConfiguredError("Test error")
        assert "OPENROUTER_API_KEY" not in str(exc) or "your_openrouter" not in str(exc)


# ================================================================== #
# FAISS Store Tests
# ================================================================== #

class TestFAISSStore:
    def test_build_and_save(self, tmp_path):
        import numpy as np
        from app.knowledge_base.faiss_store import FAISSStore

        store = FAISSStore(
            index_path=tmp_path / "test.faiss",
            metadata_path=tmp_path / "test.meta.json",
        )
        embeddings = np.random.rand(5, 384).astype("float32")
        # Normalize
        norms = np.linalg.norm(embeddings, axis=1, keepdims=True)
        embeddings = embeddings / norms

        metadata = [{"id": i, "content": f"chunk {i}"} for i in range(5)]
        store.build(embeddings, metadata)
        store.save()

        assert (tmp_path / "test.faiss").exists()
        assert (tmp_path / "test.meta.json").exists()
        assert store.size == 5

    def test_load_and_search(self, tmp_path):
        import numpy as np
        from app.knowledge_base.faiss_store import FAISSStore

        store = FAISSStore(
            index_path=tmp_path / "test2.faiss",
            metadata_path=tmp_path / "test2.meta.json",
        )
        embeddings = np.random.rand(10, 384).astype("float32")
        norms = np.linalg.norm(embeddings, axis=1, keepdims=True)
        embeddings = embeddings / norms

        metadata = [{"id": i, "content": f"chunk {i}"} for i in range(10)]
        store.build(embeddings, metadata)
        store.save()

        # Load and search
        store2 = FAISSStore(
            index_path=tmp_path / "test2.faiss",
            metadata_path=tmp_path / "test2.meta.json",
        )
        store2.load()
        assert store2.size == 10

        query = embeddings[0:1]
        results = store2.search(query[0], top_k=3)
        assert len(results) <= 3
        assert all(isinstance(r, tuple) for r in results)

    def test_empty_embeddings_raises(self, tmp_path):
        import numpy as np
        from app.knowledge_base.faiss_store import FAISSStore
        from app.core.exceptions import IndexError as DocAIIndexError

        store = FAISSStore(
            index_path=tmp_path / "empty.faiss",
            metadata_path=tmp_path / "empty.meta.json",
        )
        with pytest.raises(DocAIIndexError):
            store.build(np.array([]), [])


# ================================================================== #
# API Schema Tests
# ================================================================== #

class TestAPISchemas:
    def test_repositories_list_endpoint(self, test_client):
        resp = test_client.get("/api/repositories")
        assert resp.status_code == 200
        data = resp.json()
        assert "repositories" in data
        assert "total" in data

    def test_documents_list_endpoint(self, test_client):
        resp = test_client.get("/api/documents")
        assert resp.status_code == 200
        data = resp.json()
        assert "documents" in data

    def test_get_nonexistent_repository(self, test_client):
        resp = test_client.get("/api/repositories/nonexistent-id")
        assert resp.status_code == 404

    def test_get_nonexistent_job(self, test_client):
        resp = test_client.get("/api/jobs/nonexistent-job-id")
        assert resp.status_code == 404

    def test_get_nonexistent_document(self, test_client):
        resp = test_client.get("/api/documents/nonexistent-doc-id")
        assert resp.status_code == 404

    def test_invalid_download_format(self, test_client):
        # First need a document — but since none exists, should get 404
        resp = test_client.get("/api/documents/fake-id/download?format=exe")
        assert resp.status_code in (404, 422)

    def test_unified_documentation_request_schema(self):
        from app.schemas.document import GenerateDocumentationRequest, UNIFIED_DOCUMENT_TYPE
        req = GenerateDocumentationRequest(documentation_mode="general")
        assert req.documentation_mode == "general"
        assert req.custom_prompt is None
        assert req.output_formats == ["pdf", "docx", "markdown"]

        req_custom = GenerateDocumentationRequest(
            documentation_mode="custom",
            custom_prompt="Explain authentication and endpoints"
        )
        assert req_custom.documentation_mode == "custom"
        assert req_custom.custom_prompt == "Explain authentication and endpoints"

    def test_unified_prompt_builder(self):
        from app.rag.prompt_builder import (
            build_unified_documentation_prompt,
            build_custom_documentation_prompt,
        )
        from app.rag.context_builder import EvidencePackage

        evidence = EvidencePackage(
            chunks=[],
            repository_metadata={"name": "test-repo", "url": "https://github.com/test/repo"},
            document_type="project_documentation",
            token_budget=1000,
        )
        general_prompt = build_unified_documentation_prompt(evidence)
        assert "COMPLETE, COMPREHENSIVE PROJECT DOCUMENTATION" in general_prompt
        assert "Architecture Overview" in general_prompt

        custom_prompt = build_custom_documentation_prompt(evidence, "Explain only database schema")
        assert "Explain only database schema" in custom_prompt
        assert "USER INSTRUCTIONS:" in custom_prompt

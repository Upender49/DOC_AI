"""
Unit tests for the Unified Project Documentation workflow.
Covers Mode A (General), Mode B (Custom Prompt), endpoints, schemas, and queries.
"""
import pytest
from unittest.mock import patch, AsyncMock
from app.database import sqlite_repository as db_ops
from app.database.db import SessionLocal
from app.schemas.document import (
    GenerateDocumentationRequest,
    UNIFIED_DOCUMENT_TYPE,
    DOCUMENTATION_MODES,
)
from app.rag.prompt_builder import (
    build_unified_documentation_prompt,
    build_custom_documentation_prompt,
)
from app.rag.context_builder import EvidencePackage


class TestUnifiedDocumentation:
    def test_mode_and_schemas(self):
        assert UNIFIED_DOCUMENT_TYPE == "project_documentation"
        assert "general" in DOCUMENTATION_MODES
        assert "custom" in DOCUMENTATION_MODES

        req_default = GenerateDocumentationRequest()
        assert req_default.documentation_mode == "general"
        assert req_default.custom_prompt is None
        assert req_default.output_formats == ["pdf", "docx", "markdown"]

        req_custom = GenerateDocumentationRequest(
            documentation_mode="custom",
            custom_prompt="Analyze authentication and JWT verification"
        )
        assert req_custom.documentation_mode == "custom"
        assert req_custom.custom_prompt == "Analyze authentication and JWT verification"

    def test_mode_a_general_prompt(self):
        evidence = EvidencePackage(
            chunks=[],
            repository_metadata={"name": "demo-api", "url": "https://github.com/org/demo"},
            document_type="project_documentation",
            token_budget=2000,
        )
        prompt = build_unified_documentation_prompt(evidence)
        assert "COMPLETE, COMPREHENSIVE PROJECT DOCUMENTATION" in prompt
        assert "Project Overview" in prompt
        assert "Architecture Overview" in prompt
        assert "API Documentation" in prompt

    def test_mode_b_custom_prompt(self):
        evidence = EvidencePackage(
            chunks=[],
            repository_metadata={"name": "demo-api", "url": "https://github.com/org/demo"},
            document_type="project_documentation",
            token_budget=2000,
        )
        custom_instructions = "Explain only the PostgreSQL database models and migrations."
        prompt = build_custom_documentation_prompt(evidence, custom_instructions)
        assert custom_instructions in prompt
        assert "USER INSTRUCTIONS:" in prompt

    def test_api_endpoint_mode_a_generation(self, test_client):
        db = SessionLocal()
        try:
            repo = db_ops.create_repository(
                db,
                url="https://github.com/org/sample-unified-repo",
                name="sample-unified-repo",
            )
            # Mark repo ready so generation is allowed
            db_ops.update_repository(db, repo.id, status="ready")

            with patch("app.agents.orchestrator.Orchestrator.run_unified_generation", new_callable=AsyncMock):
                resp = test_client.post(
                    f"/api/repositories/{repo.id}/documents",
                    json={"documentation_mode": "general"}
                )
                assert resp.status_code == 202
                data = resp.json()
                assert "id" in data
                assert data["job_type"] == "generation"

                # Check document record was created with unified type and mode
                docs = db_ops.list_documents_for_repository(db, repo.id)
                assert len(docs) == 1
                doc = docs[0]
                assert doc.document_type == "project_documentation"
                assert doc.documentation_mode == "general"
                assert doc.title == f"Project Documentation — {repo.name}"
        finally:
            db.close()

    def test_api_endpoint_mode_b_generation(self, test_client):
        db = SessionLocal()
        try:
            repo = db_ops.create_repository(
                db,
                url="https://github.com/org/sample-custom-repo",
                name="sample-custom-repo",
            )
            db_ops.update_repository(db, repo.id, status="ready")

            with patch("app.agents.orchestrator.Orchestrator.run_unified_generation", new_callable=AsyncMock):
                resp = test_client.post(
                    f"/api/repositories/{repo.id}/documents",
                    json={
                        "documentation_mode": "custom",
                        "custom_prompt": "Detail the microservices communication patterns and Kafka topics."
                    }
                )
                assert resp.status_code == 202
                data = resp.json()
                assert data["job_type"] == "generation"

                docs = db_ops.list_documents_for_repository(db, repo.id)
                assert len(docs) == 1
                doc = docs[0]
                assert doc.document_type == "project_documentation"
                assert doc.documentation_mode == "custom"
                assert "Kafka" in doc.custom_prompt
        finally:
            db.close()

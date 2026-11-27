"""
DocAI Agent 3: Retrieval Agent

Retrieves relevant source evidence from the FAISS knowledge base.
Supports unified project documentation and legacy per-type retrieval.
"""
import logging
from typing import List, Dict, Any, Optional
from app.rag.retriever import Retriever, RetrievalResult
from app.rag.context_builder import EvidencePackage, build_evidence_package
from app.core.exceptions import RetrievalError

logger = logging.getLogger(__name__)

# Comprehensive queries for unified documentation — covers ALL aspects
UNIFIED_QUERIES: List[str] = [
    "project overview main entry point and application setup",
    "API routes HTTP endpoints and request handlers",
    "database models schemas and data relationships",
    "class definitions module structure and design patterns",
    "authentication authorization and security",
    "configuration environment variables and settings",
    "error handling validation and logging",
    "frontend components pages routes and UI",
    "testing test cases and test configuration",
    "deployment Docker CI/CD build and startup scripts",
    "external services integrations and third-party APIs",
    "utility functions helpers and shared libraries",
]

# Document-type specific queries for legacy retrieval
DOC_TYPE_QUERIES: Dict[str, List[str]] = {
    "srs": [
        "functional requirements and features",
        "user interface and user interaction",
        "API endpoints and routes",
        "authentication and authorization",
        "data models and database schema",
        "error handling and validation",
        "configuration and environment variables",
    ],
    "sdd": [
        "class definitions and module structure",
        "function implementations and algorithms",
        "database models and relationships",
        "API routes and handlers",
        "imports and dependencies",
        "design patterns used",
        "data flow and processing",
    ],
    "api_reference": [
        "API routes HTTP endpoints path method",
        "request parameters and body schema",
        "response models and schemas",
        "authentication middleware",
        "error response codes",
        "route decorators FastAPI Flask Django Express",
    ],
    "architecture": [
        "application structure and components",
        "main entry point and server setup",
        "database connections and models",
        "external service integrations",
        "middleware and configuration",
        "frontend and backend separation",
    ],
    "deployment": [
        "startup scripts and commands",
        "environment variables and configuration",
        "Docker Dockerfile container setup",
        "database migration and setup",
        "requirements dependencies packages",
        "build process and compilation",
    ],
    "readme": [
        "project overview and purpose",
        "main features and functionality",
        "technology stack and dependencies",
        "installation and setup steps",
        "usage examples and documentation",
        "project structure and directories",
    ],
}


class RetrievalAgent:
    """
    Agent 3: Retrieval Agent

    Supports:
    - Unified project documentation retrieval (comprehensive coverage)
    - Custom prompt-influenced retrieval
    - Legacy per-type retrieval
    """

    def __init__(self, repository_id: str) -> None:
        self.repository_id = repository_id
        self._retriever: Optional[Retriever] = None

    def _get_retriever(self) -> Retriever:
        if self._retriever is None:
            self._retriever = Retriever(self.repository_id)
        return self._retriever

    async def retrieve_for_unified_documentation(
        self,
        repository_metadata: Dict[str, Any],
        custom_prompt: Optional[str] = None,
        top_k_per_query: int = 5,
    ) -> EvidencePackage:
        """
        Retrieve comprehensive evidence for unified project documentation.

        If custom_prompt is provided, it augments the query set to ensure
        RAG retrieval is influenced by the user's specific focus areas.
        """
        queries = list(UNIFIED_QUERIES)  # copy

        # If custom prompt provided, add it as additional queries
        # Split long prompts into sentence-level queries for better retrieval
        if custom_prompt:
            # Add the full prompt as a query
            queries.append(custom_prompt[:500])
            # Also split by sentences/lines for more targeted retrieval
            for line in custom_prompt.split('\n'):
                line = line.strip()
                if len(line) > 10:  # Skip very short lines
                    queries.append(line[:200])

        retriever = self._get_retriever()

        logger.info(
            "Retrieving unified evidence using %d queries (custom_prompt=%s)",
            len(queries), bool(custom_prompt)
        )

        try:
            results = retriever.retrieve_multi(
                queries=queries,
                top_k_per_query=top_k_per_query,
            )
        except RetrievalError as exc:
            logger.warning("Retrieval failed: %s. Using empty evidence package.", exc)
            results = []

        logger.info("Retrieved %d unique chunks for unified documentation", len(results))

        return build_evidence_package(
            chunks=results,
            repository_metadata=repository_metadata,
            document_type="project_documentation",
        )

    async def retrieve_for_document(
        self,
        document_type: str,
        repository_metadata: Dict[str, Any],
        top_k_per_query: int = 5,
    ) -> EvidencePackage:
        """
        Legacy: Retrieve evidence for a specific document type.
        Kept for backward compatibility.
        """
        queries = DOC_TYPE_QUERIES.get(document_type, ["source code and implementation"])
        retriever = self._get_retriever()

        logger.info(
            "Retrieving evidence for document type '%s' using %d queries",
            document_type, len(queries)
        )

        try:
            results = retriever.retrieve_multi(
                queries=queries,
                top_k_per_query=top_k_per_query,
            )
        except RetrievalError as exc:
            logger.warning("Retrieval failed: %s. Using empty evidence package.", exc)
            results = []

        logger.info(
            "Retrieved %d unique chunks for '%s'",
            len(results), document_type
        )

        return build_evidence_package(
            chunks=results,
            repository_metadata=repository_metadata,
            document_type=document_type,
        )

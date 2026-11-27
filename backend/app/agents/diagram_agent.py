"""
DocAI Agent 5: Diagram Generation Agent

Generates, validates, and renders Mermaid diagrams from repository evidence.
"""
import logging
from typing import Dict, Any, List, Optional
from app.rag.context_builder import EvidencePackage
from app.diagrams.mermaid_generator import (
    generate_architecture_diagram,
    generate_sequence_diagram,
)
from app.diagrams.mermaid_renderer import render_diagram
from app.core.config import settings

logger = logging.getLogger(__name__)


class DiagramAgent:
    """
    Agent 5: Diagram Generation Agent

    Responsibilities:
    - Determine which diagrams are supported by evidence
    - Generate Mermaid diagram source via LLM
    - Validate syntax (bounded correction retries)
    - Attempt mermaid.ink rendering
    - Return diagram results with source preserved on failure
    """

    async def generate_diagrams(
        self,
        document_type: str,
        evidence: EvidencePackage,
        repository_name: str,
    ) -> List[Dict[str, Any]]:
        """
        Generate appropriate diagrams for the given document type.

        Returns list of diagram dicts:
        - diagram_type: str
        - title: str
        - source: str (Mermaid source, always present)
        - render_url: str or None
        - is_valid: bool
        - error: str or None
        """
        if not settings.is_llm_configured():
            logger.info("LLM not configured — skipping diagram generation.")
            return []

        if not evidence.chunks:
            logger.info("No evidence available — skipping diagram generation.")
            return []

        diagrams = []
        evidence_text = evidence.evidence_text[:1500]
        repo_meta = evidence.repository_metadata
        components = list(repo_meta.get("languages", {}).keys())
        technologies = repo_meta.get("frameworks", []) or []

        # Generate architecture diagram for relevant document types
        if document_type in ("project_documentation", "architecture", "sdd", "readme"):
            source = await generate_architecture_diagram(
                repository_name=repository_name,
                components=components,
                technologies=technologies,
                evidence_text=evidence_text,
            )
            if source:
                result = await render_diagram(source, validate=True)
                result["diagram_type"] = "architecture"
                result["title"] = "System Architecture"
                diagrams.append(result)
                logger.info("Architecture diagram generated: valid=%s", result["is_valid"])

        # Generate sequence diagram for API/SRS documents or unified documentation
        if document_type in ("project_documentation", "api_reference", "srs") and len(evidence.chunks) >= 3:
            source = await generate_sequence_diagram(
                repository_name=repository_name,
                evidence_text=evidence_text,
            )
            if source:
                result = await render_diagram(source, validate=True)
                result["diagram_type"] = "sequence"
                result["title"] = "Request Flow"
                diagrams.append(result)

        return diagrams

    def format_diagrams_for_document(self, diagrams: List[Dict[str, Any]]) -> str:
        """
        Format diagram list into Markdown section for inclusion in documents.
        Always includes Mermaid source even if external rendering failed.
        """
        if not diagrams:
            return ""

        parts = ["\n\n## Diagrams\n"]
        for diagram in diagrams:
            title = diagram.get("title", "Diagram")
            source = diagram.get("source", "")
            render_url = diagram.get("render_url")
            is_valid = diagram.get("is_valid", False)

            parts.append(f"\n### {title}\n")

            if render_url:
                parts.append(f"![{title}]({render_url})\n")

            if source:
                parts.append(f"```mermaid\n{source}\n```\n")

            if not is_valid:
                error = diagram.get("error", "Diagram syntax could not be fully validated.")
                parts.append(f"\n> ⚠️ Note: {error}\n")

        return "\n".join(parts)

"""
DocAI Context Builder

Assembles retrieved chunks into an evidence package for LLM prompts.
Applies token budget constraints to avoid exceeding model limits.
"""
import logging
from typing import List, Dict, Any, Optional
from app.core.config import settings
from app.rag.retriever import RetrievalResult

logger = logging.getLogger(__name__)

# Rough estimate: 1 token ~= 4 characters
CHARS_PER_TOKEN = 4


class EvidencePackage:
    """Assembled evidence for a documentation generation request."""
    def __init__(
        self,
        chunks: List[RetrievalResult],
        repository_metadata: Dict[str, Any],
        document_type: str,
        token_budget: int,
    ) -> None:
        self.chunks = chunks
        self.repository_metadata = repository_metadata
        self.document_type = document_type
        self.token_budget = token_budget
        self.evidence_text = self._build_evidence_text()

    def _build_evidence_text(self) -> str:
        """Build the evidence text string within the token budget."""
        if not self.chunks:
            return "No relevant source code evidence was found for this document type."

        char_budget = self.token_budget * CHARS_PER_TOKEN
        used = 0
        parts = []

        for chunk in self.chunks:
            evidence = chunk.to_evidence_string()
            if used + len(evidence) > char_budget:
                parts.append(
                    f"[{len(self.chunks) - len(parts)} additional relevant chunks "
                    "were found but excluded to stay within context limits.]"
                )
                break
            parts.append(evidence)
            used += len(evidence)

        return "\n\n".join(parts)

    def to_prompt_context(self) -> str:
        """Format the evidence package for inclusion in an LLM prompt."""
        repo = self.repository_metadata
        header = (
            f"Repository: {repo.get('name', 'Unknown')}\n"
            f"URL: {repo.get('url', 'N/A')}\n"
            f"Primary Language: {repo.get('primary_language', 'Unknown')}\n"
            f"Frameworks: {', '.join(repo.get('frameworks', []) or ['None detected'])}\n"
            f"---"
        )
        return f"{header}\n\nSOURCE CODE EVIDENCE:\n\n{self.evidence_text}"


def build_evidence_package(
    chunks: List[RetrievalResult],
    repository_metadata: Dict[str, Any],
    document_type: str,
    token_budget: Optional[int] = None,
) -> EvidencePackage:
    """Assemble an evidence package from retrieved chunks."""
    default_budget = 8000 if document_type == "project_documentation" else (settings.max_tokens_per_request // 2)
    budget = token_budget or default_budget
    return EvidencePackage(
        chunks=chunks,
        repository_metadata=repository_metadata,
        document_type=document_type,
        token_budget=budget,
    )

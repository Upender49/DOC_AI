"""
DocAI Agent 4: Documentation Generation Agent

Generates document content using the LLM with RAG evidence.
Supports unified project documentation and legacy per-type generation.
"""
import logging
from typing import Dict, Any, Optional
from app.rag.context_builder import EvidencePackage
from app.rag.prompt_builder import (
    build_prompt_for_document_type,
    build_unified_documentation_prompt,
    build_custom_documentation_prompt,
    BASE_SYSTEM_PROMPT,
)
from app.providers.openrouter_provider import get_llm_provider, LLMMessage
from app.core.config import settings
from app.core.exceptions import DocumentGenerationError, LLMNotConfiguredError

logger = logging.getLogger(__name__)

DOCUMENT_TYPE_TITLES = {
    "srs": "Software Requirements Specification",
    "sdd": "Software Design Document",
    "api_reference": "API Reference Documentation",
    "architecture": "Software Architecture Document",
    "deployment": "Deployment Guide",
    "readme": "README",
    "project_documentation": "Project Documentation",
}


class DocumentationAgent:
    """
    Agent 4: Documentation Generation Agent

    Supports:
    - Unified project documentation generation (general + custom modes)
    - Legacy per-type generation (backward compat)
    """

    async def generate_unified(
        self,
        evidence: EvidencePackage,
        repository_name: str,
        documentation_mode: str = "general",
        custom_prompt: Optional[str] = None,
    ) -> Dict[str, Any]:
        """
        Generate unified project documentation.

        Args:
            evidence: RAG evidence package
            repository_name: Name of the repository
            documentation_mode: 'general' or 'custom'
            custom_prompt: User's custom instructions (for 'custom' mode)

        Returns dict with content, title, model_used, token_usage, etc.
        """
        title = f"Project Documentation — {repository_name}"
        has_evidence = bool(evidence.chunks)

        if not settings.is_llm_configured():
            logger.warning("LLM not configured. Generating placeholder document.")
            content = self._generate_unified_placeholder(evidence, repository_name)
            return {
                "content": content,
                "title": title,
                "document_type": "project_documentation",
                "documentation_mode": documentation_mode,
                "model_used": "none (LLM not configured)",
                "token_usage": {},
                "has_evidence": has_evidence,
                "warning": (
                    "LLM is not configured. This is a placeholder document. "
                    "Add OPENROUTER_API_KEY to .env and regenerate for real documentation."
                ),
            }

        # Build the appropriate prompt
        if documentation_mode == "custom" and custom_prompt:
            prompt = build_custom_documentation_prompt(evidence, custom_prompt)
        else:
            prompt = build_unified_documentation_prompt(evidence)

        try:
            provider = get_llm_provider()
            response = await provider.complete(
                messages=[LLMMessage("user", prompt)],
                system_prompt=BASE_SYSTEM_PROMPT,
                temperature=0.3,
            )

            content = response.content
            if not content or not content.strip():
                raise DocumentGenerationError(
                    "LLM returned empty content for document generation."
                )

            logger.info(
                "Generated unified documentation for '%s': %d chars, model=%s, tokens=%s",
                repository_name, len(content),
                response.model, response.total_tokens
            )

            return {
                "content": content,
                "title": title,
                "document_type": "project_documentation",
                "documentation_mode": documentation_mode,
                "model_used": response.model,
                "token_usage": {
                    "prompt_tokens": response.prompt_tokens,
                    "completion_tokens": response.completion_tokens,
                    "total_tokens": response.total_tokens,
                },
                "has_evidence": has_evidence,
                "warning": None if has_evidence else (
                    "Limited source evidence was found. "
                    "Some sections may be incomplete."
                ),
            }

        except LLMNotConfiguredError as exc:
            raise DocumentGenerationError(str(exc)) from exc
        except DocumentGenerationError:
            raise
        except Exception as exc:
            logger.error("Unified doc generation failed for '%s': %s", repository_name, exc)
            raise DocumentGenerationError(
                f"Document generation failed: {type(exc).__name__}: {exc}"
            ) from exc

    async def generate(
        self,
        document_type: str,
        evidence: EvidencePackage,
        repository_name: str,
    ) -> Dict[str, Any]:
        """
        Legacy: Generate a document for a specific type.
        Kept for backward compatibility.
        """
        if document_type not in DOCUMENT_TYPE_TITLES:
            raise DocumentGenerationError(
                f"Unknown document type: '{document_type}'. "
                f"Valid types: {list(DOCUMENT_TYPE_TITLES.keys())}"
            )

        # Route project_documentation to unified method
        if document_type == "project_documentation":
            return await self.generate_unified(
                evidence=evidence,
                repository_name=repository_name,
            )

        title = f"{DOCUMENT_TYPE_TITLES[document_type]} — {repository_name}"
        has_evidence = bool(evidence.chunks)

        if not settings.is_llm_configured():
            logger.warning("LLM not configured. Generating placeholder document.")
            content = self._generate_placeholder(document_type, evidence, repository_name)
            return {
                "content": content,
                "title": title,
                "document_type": document_type,
                "model_used": "none (LLM not configured)",
                "token_usage": {},
                "has_evidence": has_evidence,
                "warning": (
                    "LLM is not configured. This is a placeholder document. "
                    "Add OPENROUTER_API_KEY to .env and regenerate for real documentation."
                ),
            }

        prompt = build_prompt_for_document_type(document_type, evidence)

        try:
            provider = get_llm_provider()
            response = await provider.complete(
                messages=[LLMMessage("user", prompt)],
                system_prompt=BASE_SYSTEM_PROMPT,
                temperature=0.3,
            )

            content = response.content
            if not content or not content.strip():
                raise DocumentGenerationError(
                    "LLM returned empty content for document generation."
                )

            logger.info(
                "Generated %s for '%s': %d chars, model=%s, tokens=%s",
                document_type, repository_name, len(content),
                response.model, response.total_tokens
            )

            return {
                "content": content,
                "title": title,
                "document_type": document_type,
                "model_used": response.model,
                "token_usage": {
                    "prompt_tokens": response.prompt_tokens,
                    "completion_tokens": response.completion_tokens,
                    "total_tokens": response.total_tokens,
                },
                "has_evidence": has_evidence,
                "warning": None if has_evidence else (
                    "Limited source evidence was found. "
                    "Some sections may be incomplete."
                ),
            }

        except LLMNotConfiguredError as exc:
            raise DocumentGenerationError(str(exc)) from exc
        except DocumentGenerationError:
            raise
        except Exception as exc:
            logger.error("Document generation failed for '%s': %s", document_type, exc)
            raise DocumentGenerationError(
                f"Document generation failed: {type(exc).__name__}: {exc}"
            ) from exc

    def _generate_unified_placeholder(
        self,
        evidence: EvidencePackage,
        repository_name: str,
    ) -> str:
        """Generate a placeholder unified doc when LLM is not available."""
        repo = evidence.repository_metadata
        return f"""# Project Documentation — {repository_name}

**Repository:** {repository_name}
**Generated:** Placeholder (LLM not configured)

> ⚠️ **Configuration Required**
>
> This is a placeholder document. The LLM provider is not configured.
> To generate real documentation:
> 1. Add `OPENROUTER_API_KEY=your_key` to your `.env` file
> 2. Get a free API key at https://openrouter.ai/keys
> 3. Regenerate this document

## Repository Summary

- **URL:** {repo.get('url', 'N/A')}
- **Primary Language:** {repo.get('primary_language', 'Unknown')}
- **Frameworks:** {', '.join(repo.get('frameworks', []) or ['None detected'])}
- **Source Evidence:** {len(evidence.chunks)} chunks indexed
"""

    def _generate_placeholder(
        self,
        document_type: str,
        evidence: EvidencePackage,
        repository_name: str,
    ) -> str:
        """Generate a placeholder document when LLM is not available."""
        title = DOCUMENT_TYPE_TITLES.get(document_type, document_type.upper())
        repo = evidence.repository_metadata
        return f"""# {title}

**Repository:** {repository_name}
**Generated:** Placeholder (LLM not configured)

> ⚠️ **Configuration Required**
>
> This is a placeholder document. The LLM provider is not configured.
> To generate real documentation:
> 1. Add `OPENROUTER_API_KEY=your_key` to your `.env` file
> 2. Get a free API key at https://openrouter.ai/keys
> 3. Regenerate this document

## Repository Summary

- **URL:** {repo.get('url', 'N/A')}
- **Primary Language:** {repo.get('primary_language', 'Unknown')}
- **Frameworks:** {', '.join(repo.get('frameworks', []) or ['None detected'])}
- **Source Evidence:** {len(evidence.chunks)} chunks indexed
"""

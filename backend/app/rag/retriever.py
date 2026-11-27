"""
DocAI RAG Retriever

Retrieves relevant code chunks from the FAISS index for a given query.
"""
import logging
from typing import List, Dict, Any, Optional
from app.core.config import settings
from app.core.exceptions import RetrievalError
from app.providers.embedding_provider import embed_single
from app.knowledge_base.faiss_store import load_store_for_repository

logger = logging.getLogger(__name__)


class RetrievalResult:
    """A single retrieved chunk with its relevance score."""
    def __init__(self, metadata: Dict[str, Any], score: float) -> None:
        self.file_path = metadata.get("file_path", "")
        self.language = metadata.get("language", "")
        self.symbol_name = metadata.get("symbol_name", "")
        self.symbol_type = metadata.get("symbol_type", "")
        self.start_line = metadata.get("start_line", 0)
        self.end_line = metadata.get("end_line", 0)
        self.content = metadata.get("content", "")
        self.summary = metadata.get("summary", "")
        self.score = score
        self.metadata = metadata

    def to_evidence_string(self) -> str:
        """Format this chunk as evidence text for LLM prompts."""
        ref = f"{self.file_path}:{self.start_line}-{self.end_line}"
        parts = [
            f"--- Source: {ref} ({self.language} {self.symbol_type}: {self.symbol_name}) ---",
            self.content,
        ]
        if self.summary:
            parts.insert(1, f"Summary: {self.summary}")
        return "\n".join(parts)


class Retriever:
    """Retrieves relevant evidence from a repository's knowledge base."""

    def __init__(self, repository_id: str) -> None:
        self.repository_id = repository_id
        self._store = None

    def _ensure_loaded(self) -> None:
        if self._store is None:
            try:
                self._store = load_store_for_repository(self.repository_id)
            except Exception as exc:
                raise RetrievalError(
                    f"Cannot load knowledge base for repository '{self.repository_id}': {exc}. "
                    "Ensure the repository has been analyzed first."
                ) from exc

    def retrieve(
        self,
        query: str,
        top_k: Optional[int] = None,
        threshold: Optional[float] = None,
        language_filter: Optional[str] = None,
        symbol_type_filter: Optional[str] = None,
    ) -> List[RetrievalResult]:
        """
        Retrieve the most relevant chunks for the given query.
        
        Args:
            query: The search query
            top_k: Maximum number of results (default from settings)
            threshold: Minimum relevance score (default from settings)
            language_filter: Only return chunks in this language
            symbol_type_filter: Only return chunks of this symbol type
            
        Returns:
            List of RetrievalResult objects sorted by relevance (highest first)
        """
        if not query or not query.strip():
            raise RetrievalError("Query cannot be empty.")

        top_k = top_k or settings.retrieval_top_k
        threshold = threshold if threshold is not None else settings.retrieval_relevance_threshold

        self._ensure_loaded()

        # Generate query embedding
        try:
            query_embedding = embed_single(query)
        except Exception as exc:
            raise RetrievalError(f"Failed to embed query: {exc}") from exc

        # Search the index (fetch more to allow for filtering)
        fetch_k = top_k * 3 if (language_filter or symbol_type_filter) else top_k
        raw_results = self._store.search(query_embedding, top_k=fetch_k, threshold=threshold)

        # Fallback for small repos: if threshold filtered all results, grab top chunks with threshold=0.0
        if not raw_results and threshold > 0.0:
            raw_results = self._store.search(query_embedding, top_k=fetch_k, threshold=0.0)

        results = []
        for metadata, score in raw_results:
            # Apply filters
            if language_filter and metadata.get("language") != language_filter:
                continue
            if symbol_type_filter and metadata.get("symbol_type") != symbol_type_filter:
                continue
            results.append(RetrievalResult(metadata, score))
            if len(results) >= top_k:
                break

        if not results:
            logger.info(
                "No results above threshold %.2f for query: %s...",
                threshold, query[:50]
            )

        logger.debug(
            "Retrieved %d chunks for query '%s...' (threshold=%.2f)",
            len(results), query[:40], threshold
        )
        return results

    def retrieve_multi(
        self,
        queries: List[str],
        top_k_per_query: int = 5,
    ) -> List[RetrievalResult]:
        """
        Retrieve evidence from multiple queries, deduplicating results.
        Useful for multi-section document generation.
        """
        seen_keys = set()
        all_results = []

        for query in queries:
            try:
                results = self.retrieve(query, top_k=top_k_per_query)
                for r in results:
                    key = f"{r.file_path}:{r.start_line}"
                    if key not in seen_keys:
                        seen_keys.add(key)
                        all_results.append(r)
            except RetrievalError as exc:
                logger.warning("Retrieval failed for query '%s': %s", query[:40], exc)

        # Sort by score descending
        all_results.sort(key=lambda r: r.score, reverse=True)
        return all_results

"""
DocAI Agent 2: Knowledge Base Agent

Builds and persists the FAISS vector knowledge base from repository analysis.
"""
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional
import numpy as np
from app.agents.repository_analysis_agent import RepositoryAnalysisReport
from app.parsing.tree_sitter_parser import parse_file
from app.parsing.chunker import chunk_file, CodeChunk
from app.ingestion.language_detector import detect_language
from app.providers.embedding_provider import embed_texts
from app.knowledge_base.faiss_store import create_store_for_repository
from app.core.config import settings
from app.core.exceptions import EmbeddingError

logger = logging.getLogger(__name__)

BATCH_SIZE = 64  # Embedding batch size


class KnowledgeBaseAgent:
    """
    Agent 2: Knowledge Base Agent

    Responsibilities:
    - Parse source files using Tree-sitter
    - Chunk code into searchable units
    - Generate embeddings (local sentence-transformers)
    - Build and persist FAISS index
    - Store metadata sidecar
    """

    async def build(
        self,
        report: RepositoryAnalysisReport,
        progress_callback=None,
    ) -> Dict[str, Any]:
        """
        Build the knowledge base from a repository analysis report.

        Returns dict with:
        - chunk_count: int
        - index_path: str
        - metadata_path: str
        - embedding_model: str
        - embedding_dimension: int
        """
        async def _progress(status: str, message: str):
            if progress_callback:
                await progress_callback(status, message)
            logger.info("[KB:%s] %s: %s", report.repository_id, status, message)

        clone_path = Path(report.clone_path)
        all_chunks: List[CodeChunk] = []

        await _progress("indexing", f"Parsing {report.file_count} files...")

        # --- Step 1: Parse and chunk all files ---
        for rel_path in report.source_files:
            file_path = clone_path / rel_path
            if not file_path.exists():
                continue

            language = detect_language(file_path) or "Unknown"

            try:
                # Try structural parsing first
                symbols = parse_file(file_path, language)
                chunks = chunk_file(file_path, report.repository_id, clone_path, language, symbols)

                if not chunks:
                    # Fallback to text chunking if structural yielded nothing
                    chunks = chunk_file(file_path, report.repository_id, clone_path, language, symbols=None)

                all_chunks.extend(chunks)
            except Exception as exc:
                logger.warning("Failed to chunk file '%s': %s", rel_path, exc)
                continue

        if not all_chunks:
            logger.warning("No chunks produced for repository %s", report.repository_id)
            return {
                "chunk_count": 0,
                "index_path": None,
                "metadata_path": None,
                "embedding_model": settings.embedding_model,
                "embedding_dimension": settings.embedding_dimension,
            }

        await _progress("indexing", f"Generated {len(all_chunks)} chunks. Creating embeddings...")

        # --- Step 2: Generate embeddings in batches ---
        embedding_texts = [chunk.get_embedding_text() for chunk in all_chunks]
        all_embeddings = []

        for i in range(0, len(embedding_texts), BATCH_SIZE):
            batch = embedding_texts[i:i + BATCH_SIZE]
            try:
                batch_embeddings = embed_texts(batch)
                all_embeddings.append(batch_embeddings)
                logger.debug(
                    "Embedded batch %d/%d (%d texts)",
                    i // BATCH_SIZE + 1,
                    (len(embedding_texts) + BATCH_SIZE - 1) // BATCH_SIZE,
                    len(batch)
                )
            except EmbeddingError as exc:
                logger.error("Embedding batch %d failed: %s", i // BATCH_SIZE, exc)
                continue

        if not all_embeddings:
            raise EmbeddingError("All embedding batches failed. Check sentence-transformers installation.")

        embeddings_matrix = np.vstack(all_embeddings)

        # Align chunks and embeddings (batches may have failed)
        effective_count = embeddings_matrix.shape[0]
        all_chunks = all_chunks[:effective_count]

        await _progress("indexing", f"Building FAISS index with {effective_count} vectors...")

        # --- Step 3: Build and save FAISS index ---
        store = create_store_for_repository(report.repository_id)
        metadata = [chunk.to_dict() for chunk in all_chunks]
        store.build(embeddings_matrix, metadata)
        store.save()

        await _progress("indexing", "Knowledge base persisted successfully.")

        return {
            "chunk_count": effective_count,
            "index_path": str(store.index_path),
            "metadata_path": str(store.metadata_path),
            "embedding_model": settings.embedding_model,
            "embedding_dimension": settings.embedding_dimension,
        }

"""
DocAI FAISS Vector Store

Manages FAISS indices with JSON metadata sidecars.
Supports creation, persistence, reload, and search.
"""
import json
import logging
import numpy as np
from pathlib import Path
from typing import List, Dict, Any, Optional, Tuple
from app.core.config import settings
from app.core.exceptions import IndexError as DocAIIndexError

logger = logging.getLogger(__name__)


class FAISSStore:
    """
    FAISS index wrapper with associated metadata storage.

    Each index has a .index file and a .meta.json sidecar.
    The sidecar maps integer positions to chunk metadata.
    """

    def __init__(self, index_path: Path, metadata_path: Path) -> None:
        self.index_path = index_path
        self.metadata_path = metadata_path
        self._index = None
        self._metadata: List[Dict[str, Any]] = []

    def build(
        self,
        embeddings: np.ndarray,
        metadata: List[Dict[str, Any]],
    ) -> None:
        """
        Build a FAISS index from embeddings and metadata.
        embeddings: shape (N, D)
        metadata: list of N metadata dicts (one per embedding)
        """
        try:
            import faiss
        except ImportError:
            raise DocAIIndexError(
                "faiss-cpu is not installed. Run: pip install faiss-cpu"
            )

        if len(embeddings) == 0:
            raise DocAIIndexError("Cannot build FAISS index from empty embeddings.")

        if len(embeddings) != len(metadata):
            raise DocAIIndexError(
                f"Embedding count ({len(embeddings)}) != metadata count ({len(metadata)})."
            )

        embeddings = embeddings.astype(np.float32)
        dimension = embeddings.shape[1]

        # Use IndexFlatIP for normalized vectors (cosine similarity)
        self._index = faiss.IndexFlatIP(dimension)
        self._index.add(embeddings)
        self._metadata = metadata

        logger.info(
            "Built FAISS index: dimension=%d vectors=%d",
            dimension, self._index.ntotal
        )

    def save(self) -> None:
        """Persist the index and metadata to disk."""
        if self._index is None:
            raise DocAIIndexError("No index to save. Call build() first.")

        try:
            import faiss
            self.index_path.parent.mkdir(parents=True, exist_ok=True)
            self.metadata_path.parent.mkdir(parents=True, exist_ok=True)

            faiss.write_index(self._index, str(self.index_path))

            with open(self.metadata_path, "w", encoding="utf-8") as f:
                json.dump(self._metadata, f, ensure_ascii=False, default=str)

            logger.info(
                "Saved FAISS index to %s (%d vectors)",
                self.index_path, self._index.ntotal
            )
        except Exception as exc:
            raise DocAIIndexError(f"Failed to save FAISS index: {exc}") from exc

    def load(self) -> None:
        """Load an existing index and metadata from disk."""
        if not self.index_path.exists():
            raise DocAIIndexError(f"FAISS index not found at: {self.index_path}")
        if not self.metadata_path.exists():
            raise DocAIIndexError(f"FAISS metadata not found at: {self.metadata_path}")

        try:
            import faiss
            self._index = faiss.read_index(str(self.index_path))
            with open(self.metadata_path, "r", encoding="utf-8") as f:
                self._metadata = json.load(f)
            logger.info(
                "Loaded FAISS index from %s (%d vectors)",
                self.index_path, self._index.ntotal
            )
        except DocAIIndexError:
            raise
        except Exception as exc:
            raise DocAIIndexError(f"Failed to load FAISS index: {exc}") from exc

    def search(
        self,
        query_embedding: np.ndarray,
        top_k: int = 10,
        threshold: float = 0.0,
    ) -> List[Tuple[Dict[str, Any], float]]:
        """
        Search the index for the nearest neighbors.
        Returns list of (metadata_dict, score) tuples, sorted by score descending.
        Score is dot-product (cosine similarity since vectors are normalized).
        """
        if self._index is None or self._index.ntotal == 0:
            return []

        query = query_embedding.astype(np.float32).reshape(1, -1)
        k = min(top_k, self._index.ntotal)

        distances, indices = self._index.search(query, k)
        results = []

        for dist, idx in zip(distances[0], indices[0]):
            if idx == -1:
                continue
            if dist < threshold:
                continue
            if idx < len(self._metadata):
                results.append((self._metadata[idx], float(dist)))

        return results

    @property
    def size(self) -> int:
        """Number of vectors in the index."""
        return self._index.ntotal if self._index else 0


def create_store_for_repository(repository_id: str) -> FAISSStore:
    """Create a FAISSStore with paths determined by repository_id."""
    indices_path = settings.get_indices_path()
    repo_dir = indices_path / repository_id
    repo_dir.mkdir(parents=True, exist_ok=True)

    return FAISSStore(
        index_path=repo_dir / "index.faiss",
        metadata_path=repo_dir / "metadata.json",
    )


def load_store_for_repository(repository_id: str) -> FAISSStore:
    """Load an existing FAISSStore for a repository."""
    indices_path = settings.get_indices_path()
    repo_dir = indices_path / repository_id

    store = FAISSStore(
        index_path=repo_dir / "index.faiss",
        metadata_path=repo_dir / "metadata.json",
    )
    store.load()
    return store

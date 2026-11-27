"""
DocAI Embedding Provider

Uses sentence-transformers locally by default to avoid embedding API costs.
Maintains consistent 384-dimension vectors for all-MiniLM-L6-v2.
"""
import logging
from typing import List, Optional
import numpy as np
from app.core.config import settings
from app.core.exceptions import EmbeddingError

logger = logging.getLogger(__name__)

# Lazy import — sentence-transformers takes a moment to load
_model = None
_model_name: Optional[str] = None


def _get_model():
    """Lazy-load the sentence-transformers model."""
    global _model, _model_name
    target_model = settings.embedding_model

    if _model is None or _model_name != target_model:
        logger.info("Loading embedding model: %s", target_model)
        try:
            from sentence_transformers import SentenceTransformer
            # Use the model name without the "sentence-transformers/" prefix
            model_id = target_model.replace("sentence-transformers/", "")
            _model = SentenceTransformer(model_id)
            _model_name = target_model
            logger.info("Embedding model loaded successfully.")
        except Exception as exc:
            raise EmbeddingError(
                f"Failed to load embedding model '{target_model}': {exc}. "
                "Ensure sentence-transformers is installed and internet is available for first download."
            ) from exc

    return _model


def embed_texts(texts: List[str]) -> np.ndarray:
    """
    Generate embeddings for a list of texts.
    Returns a 2D numpy array of shape (len(texts), embedding_dimension).
    """
    if not texts:
        raise EmbeddingError("Cannot embed an empty list of texts.")

    # Filter out empty strings
    cleaned = [t.strip() for t in texts]
    if not any(cleaned):
        raise EmbeddingError("All provided texts are empty.")

    try:
        model = _get_model()
        embeddings = model.encode(
            cleaned,
            batch_size=32,
            show_progress_bar=False,
            normalize_embeddings=True,
        )
        # Validate dimension
        if embeddings.shape[1] != settings.embedding_dimension:
            logger.warning(
                "Embedding dimension mismatch: expected %d, got %d. "
                "Update EMBEDDING_DIMENSION in settings.",
                settings.embedding_dimension, embeddings.shape[1]
            )
        return embeddings
    except EmbeddingError:
        raise
    except Exception as exc:
        raise EmbeddingError(f"Embedding generation failed: {exc}") from exc


def embed_single(text: str) -> np.ndarray:
    """Embed a single text, returning a 1D numpy array."""
    if not text or not text.strip():
        raise EmbeddingError("Cannot embed an empty text.")
    result = embed_texts([text])
    return result[0]


def get_embedding_dimension() -> int:
    """Return the expected embedding dimension."""
    return settings.embedding_dimension

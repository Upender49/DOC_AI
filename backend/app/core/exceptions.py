"""DocAI Custom Exception Classes"""
from typing import Optional


class DocAIError(Exception):
    """Base exception for all DocAI errors."""

    def __init__(self, message: str, details: Optional[str] = None) -> None:
        super().__init__(message)
        self.message = message
        self.details = details


class RepositoryError(DocAIError):
    """Errors related to repository operations."""
    pass


class InvalidRepositoryURLError(RepositoryError):
    """The provided repository URL is invalid or unsupported."""
    pass


class RepositoryCloneError(RepositoryError):
    """Failed to clone the repository."""
    pass


class RepositoryTooLargeError(RepositoryError):
    """Repository exceeds configured size limits."""
    pass


class RepositoryNotFoundError(RepositoryError):
    """Repository does not exist or is not accessible."""
    pass


class ParseError(DocAIError):
    """Errors during code parsing."""
    pass


class EmbeddingError(DocAIError):
    """Errors during embedding generation."""
    pass


class IndexError(DocAIError):
    """Errors related to FAISS index operations."""
    pass


class RetrievalError(DocAIError):
    """Errors during knowledge base retrieval."""
    pass


class LLMProviderError(DocAIError):
    """Errors from the LLM provider."""
    pass


class LLMAuthenticationError(LLMProviderError):
    """Authentication failure with the LLM provider."""
    pass


class LLMRateLimitError(LLMProviderError):
    """Rate limit exceeded on the LLM provider."""
    pass


class LLMTimeoutError(LLMProviderError):
    """LLM provider request timed out."""
    pass


class LLMNotConfiguredError(LLMProviderError):
    """LLM provider is not configured (missing API key)."""
    pass


class DocumentGenerationError(DocAIError):
    """Errors during document generation."""
    pass


class ExportError(DocAIError):
    """Errors during document export."""
    pass


class DiagramError(DocAIError):
    """Errors during diagram generation or rendering."""
    pass


class JobNotFoundError(DocAIError):
    """Requested job does not exist."""
    pass


class RepositoryNotReadyError(DocAIError):
    """Repository analysis is not complete."""
    pass


class StorageError(DocAIError):
    """Errors related to file storage operations."""
    pass


class PathTraversalError(StorageError):
    """Attempted path traversal detected."""
    pass

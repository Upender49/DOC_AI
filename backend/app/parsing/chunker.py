"""
DocAI Code Chunker

Converts parsed symbols and raw files into searchable chunks.
Prefers structural boundaries; falls back to text chunking.
"""
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional
from dataclasses import dataclass, asdict
from app.core.config import settings
from app.parsing.tree_sitter_parser import CodeSymbol

logger = logging.getLogger(__name__)


@dataclass
class CodeChunk:
    """A searchable unit of repository content."""
    repository_id: str
    file_path: str          # Relative path from repo root
    language: str
    symbol_name: str        # Function/class name, or "text_chunk_{n}"
    symbol_type: str        # class/function/method/import/text
    start_line: int
    end_line: int
    content: str            # The actual source text
    summary: str = ""       # Optional LLM-generated summary (added later)
    parent_name: Optional[str] = None
    chunk_index: int = 0
    metadata: Optional[Dict[str, Any]] = None

    def to_dict(self) -> Dict[str, Any]:
        return {
            "repository_id": self.repository_id,
            "file_path": self.file_path,
            "language": self.language,
            "symbol_name": self.symbol_name,
            "symbol_type": self.symbol_type,
            "start_line": self.start_line,
            "end_line": self.end_line,
            "content": self.content,
            "summary": self.summary,
            "parent_name": self.parent_name,
            "chunk_index": self.chunk_index,
            "metadata": self.metadata or {},
        }

    def get_embedding_text(self) -> str:
        """Text to embed — combines context signals."""
        parts = [
            f"File: {self.file_path}",
            f"Language: {self.language}",
            f"Type: {self.symbol_type}",
            f"Name: {self.symbol_name}",
        ]
        if self.parent_name:
            parts.append(f"Class: {self.parent_name}")
        if self.summary:
            parts.append(f"Summary: {self.summary}")
        parts.append(self.content)
        return "\n".join(parts)


def symbols_to_chunks(
    symbols: List[CodeSymbol],
    repository_id: str,
    repo_root: Path,
    file_path: Path,
) -> List[CodeChunk]:
    """Convert parsed code symbols into CodeChunks."""
    chunks = []
    try:
        relative_path = str(file_path.resolve().relative_to(repo_root.resolve()))
    except ValueError:
        relative_path = file_path.name

    # Deduplicate symbols that overlap (keep meaningful ones)
    seen_ranges = set()
    for symbol in symbols:
        range_key = (symbol.start_line, symbol.end_line, symbol.symbol_type)
        if range_key in seen_ranges:
            continue
        seen_ranges.add(range_key)

        # Skip trivially short symbols (e.g. one-line imports grouped)
        # but keep imports as they provide dependency context
        chunk = CodeChunk(
            repository_id=repository_id,
            file_path=relative_path,
            language=symbol.language,
            symbol_name=symbol.name,
            symbol_type=symbol.symbol_type,
            start_line=symbol.start_line,
            end_line=symbol.end_line,
            content=symbol.content,
            parent_name=symbol.parent_name,
            chunk_index=len(chunks),
        )
        chunks.append(chunk)

    return chunks


def text_chunks_from_file(
    file_path: Path,
    repository_id: str,
    repo_root: Path,
    language: str,
    max_size: int = None,
    overlap: int = None,
) -> List[CodeChunk]:
    """
    Split a file into overlapping text chunks.
    Used when structural parsing is unavailable.
    """
    max_size = max_size or settings.chunk_max_size
    overlap = overlap or settings.chunk_overlap

    try:
        content = file_path.read_text(encoding="utf-8", errors="replace")
    except Exception as exc:
        logger.warning("Cannot read file '%s': %s", file_path, exc)
        return []

    if not content.strip():
        return []

    try:
        relative_path = str(file_path.resolve().relative_to(repo_root.resolve()))
    except ValueError:
        relative_path = file_path.name

    chunks = []
    lines = content.splitlines()
    total_lines = len(lines)
    chunk_text = []
    chunk_start_line = 1
    chunk_idx = 0

    for line_idx, line in enumerate(lines):
        chunk_text.append(line)
        current_chars = sum(len(l) for l in chunk_text)

        if current_chars >= max_size or line_idx == total_lines - 1:
            chunk_content = "\n".join(chunk_text)
            end_line = chunk_start_line + len(chunk_text) - 1

            chunks.append(CodeChunk(
                repository_id=repository_id,
                file_path=relative_path,
                language=language,
                symbol_name=f"text_chunk_{chunk_idx}",
                symbol_type="text",
                start_line=chunk_start_line,
                end_line=end_line,
                content=chunk_content,
                chunk_index=chunk_idx,
            ))
            chunk_idx += 1

            # Overlap: keep last N lines
            if overlap > 0 and len(chunk_text) > overlap:
                overlap_lines = chunk_text[-overlap:]
                chunk_start_line = end_line - overlap + 1
                chunk_text = overlap_lines
            else:
                chunk_start_line = end_line + 1
                chunk_text = []

    return chunks


def chunk_file(
    file_path: Path,
    repository_id: str,
    repo_root: Path,
    language: str,
    symbols: Optional[List[CodeSymbol]] = None,
) -> List[CodeChunk]:
    """
    Chunk a file using structural symbols when available,
    falling back to text chunking.
    """
    if symbols:
        # Filter out single-line imports for structural chunk set
        # (they'll be included as part of their containing file text chunk)
        structural = [s for s in symbols if s.symbol_type not in ("import",) or
                      (s.end_line - s.start_line) > 0]
        if structural:
            return symbols_to_chunks(structural, repository_id, repo_root, file_path)

    # Fallback to text chunking
    return text_chunks_from_file(file_path, repository_id, repo_root, language)

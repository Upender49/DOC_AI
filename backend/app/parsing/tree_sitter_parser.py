"""
DocAI Tree-sitter Structural Parser

Extracts classes, functions, imports, and API routes from source code.
Falls back to plain-text handling for unsupported languages.
"""
import logging
from pathlib import Path
from typing import List, Optional, Dict, Any
from dataclasses import dataclass, field

logger = logging.getLogger(__name__)

# Map language names to tree-sitter grammar names
SUPPORTED_LANGUAGES = {
    "Python": "python",
    "JavaScript": "javascript",
    "TypeScript": "typescript",
    "Java": "java",
    "Go": "go",
    "C#": "c_sharp",
    "C++": "cpp",
    "C": "c",
    "PHP": "php",
    "Ruby": "ruby",
    "Rust": "rust",
}


@dataclass
class CodeSymbol:
    """A extracted code symbol (class, function, method, import)."""
    symbol_type: str        # class / function / method / import / route / variable
    name: str
    start_line: int
    end_line: int
    content: str
    language: str
    file_path: str
    parent_name: Optional[str] = None  # For methods, the containing class
    metadata: Dict[str, Any] = field(default_factory=dict)


def _try_load_language(lang_name: str):
    """Try to load a tree-sitter language grammar. Returns None on failure."""
    try:
        from tree_sitter_languages import get_language
        return get_language(lang_name)
    except Exception as exc:
        logger.debug("Cannot load tree-sitter grammar for '%s': %s", lang_name, exc)
        return None


def _get_node_text(node, source_bytes: bytes) -> str:
    """Extract text from a tree-sitter node."""
    return source_bytes[node.start_byte:node.end_byte].decode("utf-8", errors="replace")


def _parse_python(tree, source_bytes: bytes, file_path: str) -> List[CodeSymbol]:
    """Extract Python symbols from a tree-sitter AST."""
    symbols = []

    def visit(node, parent_class: Optional[str] = None):
        if node.type == "class_definition":
            name_node = node.child_by_field_name("name")
            if name_node:
                name = _get_node_text(name_node, source_bytes)
                content = _get_node_text(node, source_bytes)
                symbols.append(CodeSymbol(
                    symbol_type="class",
                    name=name,
                    start_line=node.start_point[0] + 1,
                    end_line=node.end_point[0] + 1,
                    content=content[:2000],  # Cap content size
                    language="Python",
                    file_path=file_path,
                ))
                # Recurse into class body
                for child in node.children:
                    visit(child, parent_class=name)
                return

        elif node.type == "function_definition":
            name_node = node.child_by_field_name("name")
            if name_node:
                name = _get_node_text(name_node, source_bytes)
                content = _get_node_text(node, source_bytes)
                sym_type = "method" if parent_class else "function"
                symbols.append(CodeSymbol(
                    symbol_type=sym_type,
                    name=name,
                    start_line=node.start_point[0] + 1,
                    end_line=node.end_point[0] + 1,
                    content=content[:2000],
                    language="Python",
                    file_path=file_path,
                    parent_name=parent_class,
                ))
                return

        elif node.type == "import_statement":
            content = _get_node_text(node, source_bytes)
            symbols.append(CodeSymbol(
                symbol_type="import",
                name=content.strip(),
                start_line=node.start_point[0] + 1,
                end_line=node.end_point[0] + 1,
                content=content.strip(),
                language="Python",
                file_path=file_path,
            ))
            return

        elif node.type == "import_from_statement":
            content = _get_node_text(node, source_bytes)
            symbols.append(CodeSymbol(
                symbol_type="import",
                name=content.strip(),
                start_line=node.start_point[0] + 1,
                end_line=node.end_point[0] + 1,
                content=content.strip(),
                language="Python",
                file_path=file_path,
            ))
            return

        for child in node.children:
            visit(child, parent_class=parent_class)

    visit(tree.root_node)
    return symbols


def _parse_javascript_typescript(
    tree, source_bytes: bytes, file_path: str, language: str
) -> List[CodeSymbol]:
    """Extract JS/TS symbols from a tree-sitter AST."""
    symbols = []

    def visit(node, parent_class: Optional[str] = None):
        if node.type in ("class_declaration", "class"):
            name_node = node.child_by_field_name("name")
            name = _get_node_text(name_node, source_bytes) if name_node else "<anonymous>"
            content = _get_node_text(node, source_bytes)
            symbols.append(CodeSymbol(
                symbol_type="class",
                name=name,
                start_line=node.start_point[0] + 1,
                end_line=node.end_point[0] + 1,
                content=content[:2000],
                language=language,
                file_path=file_path,
            ))
            for child in node.children:
                visit(child, parent_class=name)
            return

        elif node.type in (
            "function_declaration", "function", "arrow_function",
            "method_definition", "function_expression"
        ):
            name_node = node.child_by_field_name("name")
            name = _get_node_text(name_node, source_bytes) if name_node else "<anonymous>"
            content = _get_node_text(node, source_bytes)
            sym_type = "method" if parent_class else "function"
            symbols.append(CodeSymbol(
                symbol_type=sym_type,
                name=name,
                start_line=node.start_point[0] + 1,
                end_line=node.end_point[0] + 1,
                content=content[:2000],
                language=language,
                file_path=file_path,
                parent_name=parent_class,
            ))
            return

        elif node.type == "import_statement":
            content = _get_node_text(node, source_bytes)
            symbols.append(CodeSymbol(
                symbol_type="import",
                name=content.strip(),
                start_line=node.start_point[0] + 1,
                end_line=node.end_point[0] + 1,
                content=content.strip(),
                language=language,
                file_path=file_path,
            ))
            return

        for child in node.children:
            visit(child, parent_class=parent_class)

    visit(tree.root_node)
    return symbols


def parse_file(file_path: Path, language: str) -> List[CodeSymbol]:
    """
    Parse a source file and extract code symbols.
    Returns an empty list (with a warning) for unsupported languages.
    """
    ts_lang_name = SUPPORTED_LANGUAGES.get(language)
    if not ts_lang_name:
        logger.debug("No tree-sitter grammar for language '%s', skipping structural parse.", language)
        return []

    ts_lang = _try_load_language(ts_lang_name)
    if ts_lang is None:
        logger.debug("Tree-sitter grammar unavailable for '%s'.", language)
        return []

    try:
        from tree_sitter import Parser
        source_bytes = file_path.read_bytes()
        parser = Parser()
        parser.set_language(ts_lang)
        tree = parser.parse(source_bytes)
    except Exception as exc:
        logger.warning("Failed to parse '%s' with tree-sitter: %s", file_path, exc)
        return []

    file_path_str = str(file_path)

    try:
        if language == "Python":
            return _parse_python(tree, source_bytes, file_path_str)
        elif language in ("JavaScript", "TypeScript"):
            return _parse_javascript_typescript(tree, source_bytes, file_path_str, language)
        else:
            # Generic fallback: return empty (file will be text-chunked)
            return []
    except Exception as exc:
        logger.warning("Symbol extraction failed for '%s': %s", file_path, exc)
        return []

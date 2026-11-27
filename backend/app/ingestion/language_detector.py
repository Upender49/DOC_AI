"""Language and framework detector for repository files."""
import json
import re
from pathlib import Path
from typing import Dict, List, Optional, Tuple
from app.core.logging_config import get_logger

logger = get_logger(__name__)

# File extension to language mapping
EXTENSION_MAP: Dict[str, str] = {
    ".py": "Python",
    ".js": "JavaScript",
    ".jsx": "JavaScript",
    ".ts": "TypeScript",
    ".tsx": "TypeScript",
    ".java": "Java",
    ".go": "Go",
    ".cs": "C#",
    ".cpp": "C++",
    ".cc": "C++",
    ".cxx": "C++",
    ".c": "C",
    ".h": "C",
    ".hpp": "C++",
    ".php": "PHP",
    ".rb": "Ruby",
    ".rs": "Rust",
    ".swift": "Swift",
    ".kt": "Kotlin",
    ".scala": "Scala",
    ".r": "R",
    ".R": "R",
    ".sh": "Shell",
    ".bash": "Shell",
    ".yaml": "YAML",
    ".yml": "YAML",
    ".json": "JSON",
    ".toml": "TOML",
    ".md": "Markdown",
    ".sql": "SQL",
    ".html": "HTML",
    ".css": "CSS",
    ".scss": "CSS",
    ".dart": "Dart",
    ".lua": "Lua",
    ".pl": "Perl",
    ".ex": "Elixir",
    ".exs": "Elixir",
}

# Dependency manifest filenames to package managers
MANIFEST_MAP: Dict[str, str] = {
    "requirements.txt": "pip",
    "pyproject.toml": "pip/poetry",
    "setup.py": "pip",
    "setup.cfg": "pip",
    "Pipfile": "pipenv",
    "package.json": "npm",
    "yarn.lock": "yarn",
    "pnpm-lock.yaml": "pnpm",
    "pom.xml": "maven",
    "build.gradle": "gradle",
    "build.gradle.kts": "gradle",
    "go.mod": "go modules",
    "Cargo.toml": "cargo",
    "composer.json": "composer",
    "Gemfile": "bundler",
    "*.csproj": "nuget",
    "pubspec.yaml": "pub",
}


def detect_language(file_path: Path) -> Optional[str]:
    """Return the programming language for a file path based on extension."""
    suffix = file_path.suffix.lower()
    return EXTENSION_MAP.get(suffix)


def count_languages(files: List[Path]) -> Dict[str, int]:
    """Count files per language. Returns dict sorted by count."""
    counts: Dict[str, int] = {}
    for f in files:
        lang = detect_language(f)
        if lang and lang not in ("YAML", "JSON", "Markdown", "TOML", "SQL"):
            counts[lang] = counts.get(lang, 0) + 1
    return dict(sorted(counts.items(), key=lambda x: x[1], reverse=True))


def detect_primary_language(files: List[Path]) -> Optional[str]:
    """Return the most common programming language."""
    counts = count_languages(files)
    return next(iter(counts), None) if counts else None


def detect_manifests(repo_path: Path) -> List[str]:
    """Detect dependency manifests in the repository root and one level deep."""
    found = []
    for name in MANIFEST_MAP:
        if "*" in name:
            # Glob pattern
            pattern = name
            for p in repo_path.rglob(pattern):
                rel = str(p.relative_to(repo_path))
                found.append(rel)
        else:
            direct = repo_path / name
            if direct.exists():
                found.append(name)
            # Check one level deep
            for subdir in repo_path.iterdir():
                if subdir.is_dir():
                    nested = subdir / name
                    if nested.exists():
                        found.append(str(nested.relative_to(repo_path)))
    return list(set(found))


def detect_frameworks(repo_path: Path, files: List[Path]) -> List[str]:
    """Detect frameworks from dependency manifests and file content."""
    frameworks = []

    # Check package.json
    pkg_json = repo_path / "package.json"
    if pkg_json.exists():
        try:
            data = json.loads(pkg_json.read_text(encoding="utf-8", errors="ignore"))
            deps = {**data.get("dependencies", {}), **data.get("devDependencies", {})}
            if "react" in deps:
                frameworks.append("React")
            if "vue" in deps:
                frameworks.append("Vue")
            if "@angular/core" in deps:
                frameworks.append("Angular")
            if "next" in deps:
                frameworks.append("Next.js")
            if "express" in deps:
                frameworks.append("Express")
            if "fastify" in deps:
                frameworks.append("Fastify")
        except Exception:
            pass

    # Check requirements.txt / pyproject.toml
    req_file = repo_path / "requirements.txt"
    if req_file.exists():
        content = req_file.read_text(encoding="utf-8", errors="ignore").lower()
        if "fastapi" in content:
            frameworks.append("FastAPI")
        if "flask" in content:
            frameworks.append("Flask")
        if "django" in content:
            frameworks.append("Django")
        if "sqlalchemy" in content:
            frameworks.append("SQLAlchemy")
        if "langchain" in content:
            frameworks.append("LangChain")

    # Check for Dockerfile
    if (repo_path / "Dockerfile").exists() or (repo_path / "docker-compose.yml").exists():
        frameworks.append("Docker")

    return list(set(frameworks))


def detect_entry_points(repo_path: Path, files: List[Path]) -> List[str]:
    """Detect likely entry points."""
    entry_points = []
    candidates = ["main.py", "app.py", "server.py", "index.js", "index.ts",
                  "app.js", "app.ts", "manage.py", "wsgi.py", "asgi.py"]
    for name in candidates:
        p = repo_path / name
        if p.exists():
            entry_points.append(name)
    return entry_points

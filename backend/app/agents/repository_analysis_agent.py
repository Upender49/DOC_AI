"""
DocAI Agent 1: Repository Analysis Agent

Orchestrates repository cloning, file discovery, language detection,
and structural analysis. Produces a structured RepositoryAnalysisReport.
"""
import logging
from pathlib import Path
from typing import Optional, Dict, Any, List
from dataclasses import dataclass, field, asdict
from app.core.exceptions import RepositoryError
from app.ingestion.repository_validator import extract_repo_info
from app.ingestion.github_client import clone_repository
from app.ingestion.file_discovery import discover_files
from app.ingestion.language_detector import (
    count_languages, detect_primary_language, detect_manifests,
    detect_frameworks, detect_entry_points, detect_language
)

logger = logging.getLogger(__name__)


@dataclass
class RepositoryAnalysisReport:
    """Structured output from the Repository Analysis Agent."""
    repository_id: str
    url: str
    name: str
    owner: str
    clone_path: str
    primary_language: Optional[str]
    languages: Dict[str, int]               # {"Python": 42, "JS": 10}
    frameworks: List[str]
    dependency_manifests: List[str]
    entry_points: List[str]
    source_files: List[str]                 # Relative paths of discovered files
    file_count: int
    total_size_bytes: int
    analysis_metadata: Dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> Dict[str, Any]:
        return {
            "repository_id": self.repository_id,
            "url": self.url,
            "name": self.name,
            "owner": self.owner,
            "clone_path": self.clone_path,
            "primary_language": self.primary_language,
            "languages": self.languages,
            "frameworks": self.frameworks,
            "dependency_manifests": self.dependency_manifests,
            "entry_points": self.entry_points,
            "source_file_count": len(self.source_files),
            "file_count": self.file_count,
            "total_size_bytes": self.total_size_bytes,
        }


class RepositoryAnalysisAgent:
    """
    Agent 1: Repository Analysis Agent

    Responsibilities:
    - Validate and normalize the GitHub URL
    - Clone the repository safely
    - Discover and filter relevant files
    - Detect languages, frameworks, entry points
    - Produce a structured analysis report
    """

    async def analyze(
        self,
        url: str,
        repository_id: str,
        progress_callback=None,
    ) -> RepositoryAnalysisReport:
        """
        Run the full repository analysis pipeline.

        Args:
            url: GitHub repository HTTPS URL
            repository_id: Database ID for this repository
            progress_callback: Optional async callable(status, message)

        Returns: RepositoryAnalysisReport
        Raises: RepositoryError subclasses on failure
        """
        async def _progress(status: str, message: str):
            if progress_callback:
                await progress_callback(status, message)
            logger.info("[%s] %s: %s", repository_id, status, message)

        # --- Step 1: Validate URL ---
        await _progress("validating", "Validating repository URL...")
        repo_info = extract_repo_info(url)
        name = repo_info["name"]
        owner = repo_info["owner"]

        # --- Step 2: Clone repository ---
        await _progress("cloning", f"Cloning {owner}/{name}...")
        clone_path = clone_repository(url)

        # --- Step 3: Discover files ---
        await _progress("parsing", "Discovering and filtering files...")
        discovered_files = discover_files(clone_path)

        if not discovered_files:
            logger.warning("No analyzable files found in repository: %s", url)

        # --- Step 4: Language detection ---
        await _progress("parsing", "Detecting languages and frameworks...")
        language_counts = count_languages(discovered_files)
        primary_language = detect_primary_language(discovered_files)
        manifests = detect_manifests(clone_path)
        frameworks = detect_frameworks(clone_path, discovered_files)
        entry_points = detect_entry_points(clone_path, discovered_files)

        # --- Step 5: Calculate metrics ---
        total_size = sum(
            f.stat().st_size for f in discovered_files if f.exists()
        )

        # Convert to relative paths
        source_file_rel_paths = []
        for f in discovered_files:
            try:
                source_file_rel_paths.append(str(f.relative_to(clone_path)))
            except ValueError:
                source_file_rel_paths.append(str(f))

        await _progress("parsing", f"Analysis complete: {len(discovered_files)} files in {len(language_counts)} languages")

        return RepositoryAnalysisReport(
            repository_id=repository_id,
            url=url,
            name=name,
            owner=owner,
            clone_path=str(clone_path),
            primary_language=primary_language,
            languages=language_counts,
            frameworks=frameworks,
            dependency_manifests=manifests,
            entry_points=entry_points,
            source_files=source_file_rel_paths,
            file_count=len(discovered_files),
            total_size_bytes=total_size,
        )

"""
DocAI GitHub Client — Clones repositories using GitPython with security controls.
"""
import logging
import os
import shutil
import time
import uuid
from pathlib import Path
from typing import Optional
from app.core.config import settings
from app.core.exceptions import (
    RepositoryCloneError, RepositoryTooLargeError, RepositoryNotFoundError
)
from app.ingestion.repository_validator import extract_repo_info

logger = logging.getLogger(__name__)

# Maximum repository clone size in bytes (checked after clone)
MAX_REPO_SIZE_BYTES = settings.max_repo_size_mb * 1024 * 1024


def _get_directory_size(path: Path) -> int:
    """Calculate total size of a directory tree in bytes."""
    total = 0
    for p in path.rglob("*"):
        if p.is_file():
            try:
                total += p.stat().st_size
            except OSError:
                pass
    return total


def _cleanup_directory(path: Path) -> None:
    """Remove a directory tree, handling Windows permission issues."""
    try:
        if path.exists():
            # On Windows, .git objects may be read-only
            def remove_readonly(func, fpath, exc_info):
                os.chmod(fpath, 0o666)
                func(fpath)
            shutil.rmtree(path, onerror=remove_readonly)
    except Exception as exc:
        logger.warning("Failed to clean up directory %s: %s", path, exc)


def clone_repository(
    url: str,
    target_base: Optional[Path] = None,
) -> Path:
    """
    Clone a public GitHub repository to a temporary directory.

    Security measures:
    - URL must already be validated before calling this function
    - No credentials are passed
    - No scripts are executed
    - Size limit is enforced after cloning
    - Returns path to the cloned repository (excluding .git)

    Returns: Path to the cloned repository directory
    Raises: RepositoryCloneError, RepositoryTooLargeError, RepositoryNotFoundError
    """
    try:
        import git
    except ImportError:
        raise RepositoryCloneError(
            "GitPython is not installed. Run: pip install GitPython"
        )

    repo_info = extract_repo_info(url)
    clone_url = repo_info["clone_url"]
    repo_name = repo_info["name"]

    # Create unique target directory
    if target_base is None:
        target_base = settings.get_repos_path()
    target_base = Path(target_base)
    target_base.mkdir(parents=True, exist_ok=True)

    repo_dir = target_base / f"{repo_name}_{uuid.uuid4().hex[:8]}"

    logger.info("Cloning repository: %s -> %s", clone_url, repo_dir)
    start_time = time.time()

    try:
        git.Repo.clone_from(
            clone_url,
            str(repo_dir),
            depth=1,        # Shallow clone — we don't need history
            no_local=True,  # Always clone over network
            env={           # Never pass credentials to subprocess
                "GIT_TERMINAL_PROMPT": "0",
                "GIT_ASKPASS": "echo",
            },
        )
    except git.exc.GitCommandError as exc:
        error_str = str(exc).lower()
        _cleanup_directory(repo_dir)

        if "repository not found" in error_str or "not found" in error_str or "404" in error_str:
            raise RepositoryNotFoundError(
                f"Repository not found or is private: {url}. "
                "Only public repositories are supported."
            ) from exc
        if "authentication" in error_str or "credentials" in error_str:
            raise RepositoryCloneError(
                f"Authentication required for {url}. "
                "Only public repositories are supported."
            ) from exc
        raise RepositoryCloneError(
            f"Failed to clone repository {url}: {type(exc).__name__}. "
            "Check that the repository URL is correct and accessible."
        ) from exc
    except Exception as exc:
        _cleanup_directory(repo_dir)
        raise RepositoryCloneError(
            f"Unexpected error cloning {url}: {type(exc).__name__}"
        ) from exc

    elapsed = time.time() - start_time
    logger.info("Repository cloned in %.1fs", elapsed)

    # Check size after clone
    repo_size = _get_directory_size(repo_dir)
    if repo_size > MAX_REPO_SIZE_BYTES:
        _cleanup_directory(repo_dir)
        raise RepositoryTooLargeError(
            f"Repository size ({repo_size // (1024*1024)}MB) exceeds the "
            f"limit of {settings.max_repo_size_mb}MB. "
            "Please use a smaller repository."
        )

    logger.info(
        "Clone complete: size=%.1fMB files in directory=%s",
        repo_size / (1024 * 1024), repo_dir
    )
    return repo_dir


def cleanup_repository(repo_path: Path) -> None:
    """Remove a cloned repository from disk."""
    logger.info("Cleaning up repository: %s", repo_path)
    _cleanup_directory(repo_path)

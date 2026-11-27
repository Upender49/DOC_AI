"""File discovery with security-aware filtering."""
import os
from pathlib import Path
from typing import List, Set, Optional
from app.core.logging_config import get_logger

logger = get_logger(__name__)

# Directories to exclude entirely
EXCLUDED_DIRS: Set[str] = {
    ".git", ".svn", ".hg",
    "node_modules", "bower_components",
    "vendor", "third_party",
    "dist", "build", "out", "output",
    ".venv", "venv", "env", ".env",
    "__pycache__", ".pytest_cache", ".mypy_cache",
    ".tox", ".eggs",
    "coverage", ".coverage",
    ".idea", ".vscode",
    "target",  # Java/Rust
    "bin", "obj",  # .NET
    ".next", ".nuxt",
    "public", "static",  # Often generated
}

# File extensions to exclude
EXCLUDED_EXTENSIONS: Set[str] = {
    # Compiled artifacts
    ".pyc", ".pyo", ".pyd", ".class", ".jar", ".war", ".ear",
    ".o", ".so", ".dll", ".exe", ".lib", ".a",
    # Archives
    ".zip", ".tar", ".gz", ".bz2", ".7z", ".rar", ".whl",
    # Images
    ".png", ".jpg", ".jpeg", ".gif", ".svg", ".ico", ".bmp", ".webp",
    # Fonts
    ".ttf", ".woff", ".woff2", ".eot",
    # Documents
    ".pdf", ".docx", ".xlsx", ".pptx",
    # Data
    ".parquet", ".feather", ".h5", ".hdf5", ".pkl", ".pickle",
    # Media
    ".mp4", ".mp3", ".wav", ".avi",
    # Lock files (mostly generated)
    ".lock",
    # Databases
    ".db", ".sqlite", ".sqlite3",
}

# Specific filenames to exclude
EXCLUDED_FILENAMES: Set[str] = {
    "package-lock.json", "yarn.lock", "pnpm-lock.yaml",
    "poetry.lock", "Pipfile.lock", "Cargo.lock",
    ".gitignore", ".gitattributes", ".editorconfig",
    ".eslintignore", ".prettierignore",
    "LICENSE", "LICENSE.md", "LICENSE.txt",
    ".DS_Store", "Thumbs.db",
}

# Maximum file size to include (1MB)
MAX_FILE_SIZE_BYTES = 1 * 1024 * 1024

# Minimum text file content ratio (to detect binary files)
BINARY_THRESHOLD = 0.3


def is_binary_file(file_path: Path, sample_size: int = 8192) -> bool:
    """Return True if the file appears to be binary."""
    try:
        with open(file_path, "rb") as f:
            chunk = f.read(sample_size)
        if not chunk:
            return False
        # Count non-printable, non-whitespace bytes
        non_text = sum(1 for b in chunk if b < 9 or (13 < b < 32) or b == 127)
        return (non_text / len(chunk)) > BINARY_THRESHOLD
    except (IOError, OSError):
        return True


def is_safe_symlink(path: Path, base: Path) -> bool:
    """Return True only if a symlink resolves within base directory."""
    try:
        resolved = path.resolve()
        base_resolved = base.resolve()
        return str(resolved).startswith(str(base_resolved))
    except Exception:
        return False


def discover_files(
    repo_path: Path,
    max_files: int = 10000,
    max_file_size_bytes: int = MAX_FILE_SIZE_BYTES,
) -> List[Path]:
    """
    Discover source files in the repository, applying security filters.
    Returns a list of absolute paths to includable files.
    """
    discovered: List[Path] = []
    skipped_binary = 0
    skipped_excluded = 0
    skipped_large = 0
    skipped_symlink = 0

    repo_path = repo_path.resolve()

    for root, dirs, files in os.walk(repo_path, followlinks=False):
        root_path = Path(root)

        # Filter excluded directories in-place
        dirs[:] = [
            d for d in dirs
            if d not in EXCLUDED_DIRS
            and not d.startswith(".")
            or d in (".github",)  # Keep .github for CI/CD info
        ]

        for filename in files:
            if len(discovered) >= max_files:
                logger.warning("File limit %d reached, stopping discovery.", max_files)
                break

            file_path = root_path / filename

            # Skip excluded filenames
            if filename in EXCLUDED_FILENAMES:
                skipped_excluded += 1
                continue

            # Skip excluded extensions
            if file_path.suffix.lower() in EXCLUDED_EXTENSIONS:
                skipped_excluded += 1
                continue

            # Handle symlinks safely
            if file_path.is_symlink():
                if not is_safe_symlink(file_path, repo_path):
                    logger.warning("Skipping unsafe symlink: %s", file_path)
                    skipped_symlink += 1
                    continue

            # Skip files that are too large
            try:
                size = file_path.stat().st_size
                if size > max_file_size_bytes:
                    skipped_large += 1
                    continue
                if size == 0:
                    continue
            except (OSError, IOError):
                continue

            # Skip binary files
            if is_binary_file(file_path):
                skipped_binary += 1
                continue

            discovered.append(file_path)

    logger.info(
        "File discovery: found=%d skipped_excluded=%d skipped_binary=%d skipped_large=%d skipped_symlink=%d",
        len(discovered), skipped_excluded, skipped_binary, skipped_large, skipped_symlink,
    )
    return discovered

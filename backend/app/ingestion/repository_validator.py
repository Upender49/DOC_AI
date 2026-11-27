"""Repository URL Validator — validates and normalizes GitHub repository URLs."""
import re
import ipaddress
from urllib.parse import urlparse
from app.core.exceptions import InvalidRepositoryURLError
from app.core.logging_config import get_logger

logger = get_logger(__name__)

# Only GitHub HTTPS URLs
GITHUB_URL_PATTERN = re.compile(
    r'^https://github\.com/([A-Za-z0-9_.-]+)/([A-Za-z0-9_.-]+)/?$'
)

# Blocked private IP ranges and hostnames
BLOCKED_HOSTS = {
    "localhost", "127.0.0.1", "0.0.0.0", "::1",
    "169.254.169.254",  # AWS metadata
    "metadata.google.internal",
}

PRIVATE_RANGES = [
    ipaddress.ip_network("10.0.0.0/8"),
    ipaddress.ip_network("172.16.0.0/12"),
    ipaddress.ip_network("192.168.0.0/16"),
    ipaddress.ip_network("127.0.0.0/8"),
    ipaddress.ip_network("169.254.0.0/16"),
    ipaddress.ip_network("::1/128"),
    ipaddress.ip_network("fc00::/7"),
]


def validate_github_url(url: str) -> str:
    """
    Validate and normalize a GitHub repository URL.
    Returns the normalized URL or raises InvalidRepositoryURLError.
    """
    if not url or not isinstance(url, str):
        raise InvalidRepositoryURLError("Repository URL must be a non-empty string.")

    url = url.strip()

    # Strip trailing slash and .git suffix for normalization
    url = url.rstrip("/")
    if url.endswith(".git"):
        url = url[:-4]

    # Parse and validate scheme
    parsed = urlparse(url)

    if parsed.scheme != "https":
        raise InvalidRepositoryURLError(
            f"Only HTTPS URLs are supported. Got scheme: '{parsed.scheme}'. "
            f"Example: https://github.com/owner/repository"
        )

    if parsed.netloc != "github.com":
        raise InvalidRepositoryURLError(
            f"Only GitHub repositories are supported. Got host: '{parsed.netloc}'. "
            f"Example: https://github.com/owner/repository"
        )

    # Block private/internal hosts
    hostname = parsed.hostname or ""
    if hostname in BLOCKED_HOSTS:
        raise InvalidRepositoryURLError(
            f"Repository host '{hostname}' is not allowed."
        )

    # Check if hostname is a private IP
    try:
        addr = ipaddress.ip_address(hostname)
        for private_range in PRIVATE_RANGES:
            if addr in private_range:
                raise InvalidRepositoryURLError(
                    f"Repository host '{hostname}' is a private IP address and is not allowed."
                )
    except ValueError:
        pass  # Not an IP address — fine

    # Validate GitHub URL structure
    match = GITHUB_URL_PATTERN.match(url)
    if not match:
        raise InvalidRepositoryURLError(
            f"Invalid GitHub repository URL format. "
            f"Expected: https://github.com/owner/repository. Got: {url!r}"
        )

    owner, repo_name = match.group(1), match.group(2)
    logger.debug("Validated repository URL: owner=%s repo=%s", owner, repo_name)

    return url


def extract_repo_info(url: str) -> dict:
    """
    Extract owner and repository name from a validated GitHub URL.
    Returns {'owner': str, 'name': str, 'url': str}
    """
    url = validate_github_url(url)
    match = GITHUB_URL_PATTERN.match(url)
    if not match:
        raise InvalidRepositoryURLError(f"Cannot extract repo info from URL: {url!r}")
    return {
        "owner": match.group(1),
        "name": match.group(2),
        "url": url,
        "clone_url": f"{url}.git",
    }

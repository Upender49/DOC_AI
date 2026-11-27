"""
DocAI Mermaid Renderer

Attempts to render Mermaid diagrams to PNG via mermaid.ink.
Fails gracefully — the Mermaid source is always preserved.
"""
import base64
import logging
from typing import Optional
import httpx

logger = logging.getLogger(__name__)

MERMAID_INK_BASE_URL = "https://mermaid.ink"
RENDER_TIMEOUT_SECONDS = 15


def encode_for_mermaid_ink(source: str) -> str:
    """Encode Mermaid source for the mermaid.ink URL format."""
    encoded = base64.urlsafe_b64encode(source.encode("utf-8")).decode("utf-8")
    return encoded


async def render_to_url(source: str) -> Optional[str]:
    """
    Attempt to render Mermaid source via mermaid.ink.
    Returns the image URL if successful, None if rendering fails.
    
    Never raises exceptions — diagram source is always preserved.
    """
    try:
        encoded = encode_for_mermaid_ink(source)
        url = f"{MERMAID_INK_BASE_URL}/img/{encoded}"

        async with httpx.AsyncClient(timeout=RENDER_TIMEOUT_SECONDS) as client:
            response = await client.get(url)
            if response.status_code == 200:
                return url
            logger.warning(
                "mermaid.ink rendering failed with HTTP %d for diagram.",
                response.status_code
            )
            return None
    except Exception as exc:
        logger.warning("mermaid.ink rendering unavailable: %s", type(exc).__name__)
        return None


async def render_diagram(
    source: str,
    validate: bool = True,
) -> dict:
    """
    Full diagram pipeline:
    1. Validate syntax
    2. Attempt correction if invalid (bounded retries)
    3. Attempt mermaid.ink rendering
    4. Return result with source always preserved
    
    Returns dict with:
    - source: str (always present)
    - render_url: str or None
    - is_valid: bool
    - error: str or None
    """
    from app.diagrams.mermaid_validator import validate_and_correct, is_valid_mermaid

    result = {
        "source": source,
        "render_url": None,
        "is_valid": False,
        "error": None,
    }

    if validate:
        corrected_source, is_valid = await validate_and_correct(source)
        result["source"] = corrected_source
        result["is_valid"] = is_valid
    else:
        is_valid, error = is_valid_mermaid(source)
        result["is_valid"] = is_valid
        result["error"] = error

    # Attempt rendering even if validation is uncertain
    render_url = await render_to_url(result["source"])
    result["render_url"] = render_url

    if not render_url:
        result["error"] = (
            result.get("error") or
            "Diagram source preserved. External rendering unavailable."
        )

    return result

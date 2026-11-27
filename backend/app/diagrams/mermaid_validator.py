"""
DocAI Mermaid Validator

Validates and corrects Mermaid syntax.
Bounded retries: max 3 correction attempts.
"""
import logging
import re
from typing import Optional, Tuple
from app.core.config import settings
from app.core.logging_config import get_logger

logger = get_logger(__name__)

# Keywords that start valid Mermaid diagrams
VALID_STARTERS = (
    'flowchart', 'graph', 'sequenceDiagram', 'classDiagram',
    'erDiagram', 'stateDiagram-v2', 'stateDiagram',
    'gantt', 'pie', 'gitGraph',
)

# Common syntax errors and their indicators
KNOWN_ERROR_PATTERNS = [
    r'[^a-zA-Z0-9_"\[\](){}\-\>|/\\\s\n.,;:#\'=]',  # Unusual characters
]


def is_valid_mermaid(source: str) -> Tuple[bool, Optional[str]]:
    """
    Basic Mermaid syntax validation.
    Returns (is_valid, error_message_or_None).
    
    Note: Full validation requires a JS runtime. This is a heuristic check.
    """
    if not source or not source.strip():
        return False, "Empty diagram source."

    stripped = source.strip()

    # Must start with a valid diagram type
    if not any(stripped.startswith(k) for k in VALID_STARTERS):
        return False, (
            f"Diagram does not start with a valid Mermaid keyword. "
            f"Valid starters: {', '.join(VALID_STARTERS[:5])}..."
        )

    # Check for balanced brackets (basic check)
    brackets = {'[': ']', '(': ')', '{': '}'}
    stack = []
    in_string = False
    for ch in stripped:
        if ch == '"':
            in_string = not in_string
        if not in_string:
            if ch in brackets:
                stack.append(brackets[ch])
            elif ch in brackets.values():
                if not stack or stack[-1] != ch:
                    return False, f"Unbalanced bracket: '{ch}'"
                stack.pop()

    if stack:
        return False, f"Unclosed bracket(s): {''.join(stack)}"

    return True, None


async def validate_and_correct(
    source: str,
    max_retries: int = None,
) -> Tuple[str, bool]:
    """
    Validate Mermaid source and attempt LLM correction if invalid.
    
    Returns:
        (final_source, is_valid) — always returns the best source available
    
    Never raises exceptions — always provides a usable result.
    """
    max_retries = max_retries or settings.max_diagram_retries
    is_valid, error = is_valid_mermaid(source)

    if is_valid:
        return source, True

    logger.warning("Mermaid validation failed: %s", error)

    # Try LLM correction
    for attempt in range(max_retries):
        try:
            corrected = await _request_correction(source, error)
            if corrected:
                is_valid, new_error = is_valid_mermaid(corrected)
                if is_valid:
                    logger.info("Mermaid corrected on attempt %d.", attempt + 1)
                    return corrected, True
                error = new_error
                source = corrected  # Use corrected version for next attempt
        except Exception as exc:
            logger.warning("LLM correction attempt %d failed: %s", attempt + 1, exc)
            break

    logger.warning("Mermaid correction failed after %d attempts. Preserving original.", max_retries)
    return source, False


async def _request_correction(source: str, error: Optional[str]) -> Optional[str]:
    """Ask the LLM to fix a Mermaid diagram."""
    try:
        from app.providers.openrouter_provider import get_llm_provider
        from app.diagrams.mermaid_generator import extract_mermaid_source

        prompt = f"""Fix this Mermaid diagram syntax error: {error}

Current diagram:
```mermaid
{source}
```

Return ONLY the corrected Mermaid code in a ```mermaid code block.
Do not change the diagram content, only fix syntax errors."""

        provider = get_llm_provider()
        response = await provider.complete_text(prompt=prompt, temperature=0.0)
        return extract_mermaid_source(response)
    except Exception as exc:
        logger.debug("Correction request failed: %s", exc)
        return None

"""
DocAI Mermaid Diagram Generator

Generates Mermaid diagrams from repository evidence using the LLM.
"""
import logging
import re
from typing import Optional, List, Dict, Any
from app.core.config import settings
from app.core.exceptions import DiagramError
from app.providers.openrouter_provider import get_llm_provider, LLMMessage

logger = logging.getLogger(__name__)


SYSTEM_PROMPT = """You are an expert Mermaid diagram generator.
Generate ONLY valid Mermaid syntax. 
Do not add any text before or after the Mermaid code block.
Output ONLY:
```mermaid
[diagram content here]
```
Use only supported Mermaid diagram types: flowchart, sequenceDiagram, classDiagram, erDiagram, stateDiagram-v2."""


def extract_mermaid_source(llm_response: str) -> Optional[str]:
    """Extract Mermaid source from an LLM response."""
    # Try fenced code block first
    pattern = r'```mermaid\s*\n(.*?)\n```'
    match = re.search(pattern, llm_response, re.DOTALL)
    if match:
        return match.group(1).strip()
    # Try without language tag
    pattern2 = r'```\s*\n((?:flowchart|graph|sequenceDiagram|classDiagram|erDiagram|stateDiagram).*?)\n```'
    match2 = re.search(pattern2, llm_response, re.DOTALL)
    if match2:
        return match2.group(1).strip()
    # If response starts with a valid mermaid keyword, return it directly
    stripped = llm_response.strip()
    valid_starts = ('flowchart', 'graph', 'sequenceDiagram', 'classDiagram',
                    'erDiagram', 'stateDiagram')
    if any(stripped.startswith(k) for k in valid_starts):
        return stripped
    return None


async def generate_architecture_diagram(
    repository_name: str,
    components: List[str],
    technologies: List[str],
    evidence_text: str,
) -> Optional[str]:
    """Generate a system architecture flowchart."""
    prompt = f"""Generate a Mermaid flowchart diagram for the system architecture of '{repository_name}'.

Components detected: {', '.join(components[:10]) if components else 'Unknown'}
Technologies: {', '.join(technologies[:10]) if technologies else 'Unknown'}

Evidence from source code:
{evidence_text[:1000]}

Generate a flowchart TD showing the main components and their relationships.
Use ONLY evidence from the code — do not invent components."""

    try:
        provider = get_llm_provider()
        response = await provider.complete_text(
            prompt=prompt,
            system_prompt=SYSTEM_PROMPT,
            temperature=0.1,
        )
        return extract_mermaid_source(response)
    except Exception as exc:
        logger.warning("Failed to generate architecture diagram: %s", exc)
        return None


async def generate_sequence_diagram(
    repository_name: str,
    evidence_text: str,
) -> Optional[str]:
    """Generate a sequence diagram for the main flow."""
    prompt = f"""Generate a Mermaid sequenceDiagram for '{repository_name}'.

Based on this evidence:
{evidence_text[:1000]}

Show the main request/response flow between components.
Only include actors visible in the code."""

    try:
        provider = get_llm_provider()
        response = await provider.complete_text(
            prompt=prompt,
            system_prompt=SYSTEM_PROMPT,
            temperature=0.1,
        )
        return extract_mermaid_source(response)
    except Exception as exc:
        logger.warning("Failed to generate sequence diagram: %s", exc)
        return None

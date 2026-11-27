"""
DocAI Prompt Builder

Builds prompts for the LLM — now primarily for unified project documentation.
Legacy per-type prompts are preserved for backward compatibility.
"""
from typing import Dict, Optional
from app.rag.context_builder import EvidencePackage

# System prompt shared by all document generators
BASE_SYSTEM_PROMPT = """You are an expert software documentation writer.
You generate professional technical documentation based on actual source code evidence.

Critical rules:
1. Only document what is ACTUALLY PRESENT in the provided source code evidence.
2. Clearly distinguish between:
   - VERIFIED: Features directly visible in the source code
   - INFERRED: Reasonable conclusions from the evidence
   - UNKNOWN: Information not determinable from available code
3. When evidence is insufficient for a section, state explicitly: 'Insufficient evidence to document this section.'
4. Never invent API endpoints, class names, function signatures, or file paths.
5. Include source references in format: [file.py:L10-L25] when citing specific code.
6. Use professional, clear technical writing.
7. Structure output with proper Markdown headings."""


def build_unified_documentation_prompt(evidence: EvidencePackage) -> str:
    """Build prompt for comprehensive unified project documentation (Mode A: General)."""
    return f"""Based on the source code evidence below, generate a COMPLETE, COMPREHENSIVE PROJECT DOCUMENTATION document.

This document must explain the entire repository clearly and professionally.
Include ONLY sections that are relevant based on the evidence. Skip sections where there is no supporting evidence.

Possible sections to include (use only those supported by evidence):

1. **Project Overview** — What the project is, why it exists, what problem it solves
2. **Features** — Key capabilities derived from actual source code
3. **Technology Stack** — Languages, frameworks, libraries, tools detected
4. **Architecture Overview** — How components are organized, high-level design
5. **Project Structure** — Directory layout and purpose of key files/folders
6. **Getting Started** — Prerequisites, installation steps, environment setup
7. **Configuration** — Environment variables, config files, settings
8. **Running the Application** — How to start, develop, and use the application locally
9. **API Documentation** — Endpoints, methods, request/response schemas (if API exists)
10. **Database Design** — Models, relationships, migrations (if database exists)
11. **Component Deep Dive** — Detailed explanation of major modules/classes
12. **Data Flow** — How data moves through the system
13. **Authentication & Authorization** — Security mechanisms (if present)
14. **Testing** — Test setup, running tests, test structure
15. **Deployment** — Build process, deployment options, CI/CD (if evidence exists)
16. **Error Handling** — Error strategy, logging, monitoring approach
17. **Dependencies** — Key external dependencies and their purposes
18. **Known Limitations** — Current constraints and areas for improvement
19. **Contributing Guide** — How a new developer can get started
20. **Glossary** — Technical terms specific to the project
21. **Appendix** — Additional reference material

Rules:
- Generate ONE cohesive document, not separate documents
- Use professional Markdown formatting with proper heading hierarchy
- Include Mermaid diagrams where architecture or data flow is evident
- Include source references [file.py:L10-L25] for specific claims
- If a section has no evidence, OMIT IT entirely (don't write "Insufficient evidence")
- Write for a developer who needs to understand and work on this project
- Be thorough but accurate — never fabricate information

{evidence.to_prompt_context()}

Generate the complete project documentation now:"""


def build_custom_documentation_prompt(
    evidence: EvidencePackage,
    custom_prompt: str,
) -> str:
    """Build prompt for custom-directed documentation (Mode B: Custom)."""
    return f"""Based on the source code evidence below, generate documentation following the user's specific instructions.

USER INSTRUCTIONS:
{custom_prompt}

Rules:
- Follow the user's instructions as closely as possible
- Only document what is ACTUALLY PRESENT in the source code evidence
- Use professional Markdown formatting
- Include source references [file.py:L10-L25] for specific claims
- If the user asks about something not present in the evidence, state this clearly
- Generate ONE cohesive document
- Be thorough but accurate — never fabricate information

{evidence.to_prompt_context()}

Generate the documentation following the user's instructions now:"""


# ------------------------------------------------------------------ #
# Legacy document-type specific prompt templates (kept for compat)
# ------------------------------------------------------------------ #

def build_srs_prompt(evidence: EvidencePackage) -> str:
    return f"""
Based on the source code evidence below, generate a Software Requirements Specification (SRS) document.

Document requirements:
- Use IEEE 830 / IEEE 29148 format as a guide
- Include ALL of these sections (mark sections as 'Insufficient evidence' if needed):
  1. Introduction (Purpose, Scope, Definitions)
  2. Overall Description (Product Perspective, User Classes, Assumptions)
  3. Functional Requirements (derived from the actual code)
  4. Non-functional Requirements (performance, security, reliability — from evidence)
  5. External Interface Requirements (APIs, UI, hardware)
  6. System Constraints
  7. Traceability Matrix (requirements traced to source files)
  8. Missing Information (what was not determinable)
- Format: Markdown with numbered requirements (e.g., FR-001, NFR-001)
- Never invent requirements not supported by the code

{evidence.to_prompt_context()}

Generate the complete SRS document now:"""


def build_sdd_prompt(evidence: EvidencePackage) -> str:
    return f"""
Based on the source code evidence below, generate a Software Design Document (SDD).

Document requirements:
- Include ALL of these sections (mark as 'Insufficient evidence' if needed):
  1. System Overview
  2. Architecture Description
  3. Major Components and Their Responsibilities
  4. Module Interactions and Data Flow
  5. Data Models and Database Design
  6. API Interactions
  7. Authentication and Authorization
  8. Error Handling Strategy
  9. Security Considerations
  10. Key Design Decisions
  11. Dependencies
  12. Known Limitations
  13. Source File References
- Include Mermaid diagrams where evidence supports them
- Never invent class names or module structures not visible in the code

{evidence.to_prompt_context()}

Generate the complete SDD now:"""


def build_api_reference_prompt(evidence: EvidencePackage) -> str:
    return f"""
Based on the source code evidence below, generate an API Reference document.

Document requirements:
- Extract ONLY routes/endpoints that are ACTUALLY DEFINED in the source code
- For each endpoint include: HTTP Method, Path, Description, Request Parameters, Request Body Schema, Response Schema, Authentication, Error responses, Source file reference
- If no API routes are found, state this clearly
- Do NOT fabricate endpoint paths, parameters, or response schemas

{evidence.to_prompt_context()}

Generate the complete API Reference now:"""


def build_architecture_prompt(evidence: EvidencePackage) -> str:
    return f"""
Based on the source code evidence below, generate a Software Architecture Document.

Document requirements:
- Include: Architecture Overview, Technology Stack, Major Components, Component Relationships, Data Flow, Integration Points, External Services, Database and Storage, Security Architecture, Architecture Limitations
- Generate Mermaid diagrams where evidence supports them
- Use only evidence from the provided source code

{evidence.to_prompt_context()}

Generate the complete Architecture document now:"""


def build_deployment_prompt(evidence: EvidencePackage) -> str:
    return f"""
Based on the source code evidence below, generate a Deployment Guide.

Document requirements:
- Include: Prerequisites, Runtime Requirements, Installation Steps, Environment Configuration, Build Commands, Database Setup, Starting the Application, Deployment Options, Health Checks, Troubleshooting
- Only include commands found in the repository
- Mark unverified commands clearly

{evidence.to_prompt_context()}

Generate the complete Deployment Guide now:"""


def build_readme_prompt(evidence: EvidencePackage) -> str:
    return f"""
Based on the source code evidence below, generate a comprehensive README.md document.

Document requirements:
- Include: Project Title and Description, Features, Technology Stack, Architecture Overview, Prerequisites, Installation, Environment Setup, Running Locally, API Usage Examples, Project Structure, Testing, Known Limitations, Contributing
- Use shields.io badges for languages/frameworks where appropriate
- Be honest about limitations

{evidence.to_prompt_context()}

Generate the complete README.md now:"""


DOC_TYPE_PROMPT_MAP = {
    "srs": build_srs_prompt,
    "sdd": build_sdd_prompt,
    "api_reference": build_api_reference_prompt,
    "architecture": build_architecture_prompt,
    "deployment": build_deployment_prompt,
    "readme": build_readme_prompt,
}


def build_prompt_for_document_type(
    document_type: str, evidence: EvidencePackage
) -> str:
    """Build the appropriate prompt for the given document type."""
    builder = DOC_TYPE_PROMPT_MAP.get(document_type)
    if not builder:
        raise ValueError(
            f"Unknown document type: '{document_type}'. "
            f"Valid types: {list(DOC_TYPE_PROMPT_MAP.keys())}"
        )
    return builder(evidence)

"""
DocAI Markdown Parser & Structured Document Model

Parses canonical Markdown documentation into typed structural document elements
(headings, tables, code blocks, callouts, lists, diagrams) for high-fidelity export
to ReportLab (PDF) and python-docx (DOCX).
"""
import re
from dataclasses import dataclass, field
from typing import List, Optional, Dict, Any
from markdown_it import MarkdownIt


@dataclass
class CoverPageMetadata:
    """Document and repository metadata for the cover page."""
    title: str = "Project Documentation"
    subtitle: str = "Complete Project Documentation"
    repository_name: str = "Unknown Repository"
    repository_url: str = "N/A"
    primary_language: str = "Unknown"
    frameworks: List[str] = field(default_factory=list)
    documentation_mode: str = "General"
    custom_prompt: Optional[str] = None
    model_used: str = "N/A"
    tokens_used: str = "N/A"
    generated_at: str = ""


@dataclass
class HeadingElement:
    level: int
    text: str
    slug: str
    raw: str


@dataclass
class ParagraphElement:
    text: str
    raw: str


@dataclass
class TableElement:
    headers: List[str]
    rows: List[List[str]]
    alignments: List[str]


@dataclass
class CodeElement:
    language: str
    code: str


@dataclass
class CalloutElement:
    kind: str  # 'note', 'warning', 'tip', 'important'
    title: str
    text: str


@dataclass
class ListElement:
    ordered: bool
    items: List[str]


@dataclass
class DiagramElement:
    title: str
    diagram_type: str
    source: str
    image_path: Optional[str] = None
    render_url: Optional[str] = None
    is_valid: bool = True
    error: Optional[str] = None


@dataclass
class HRElement:
    pass


@dataclass
class DocumentModel:
    """Complete parsed structured representation of a documentation document."""
    metadata: CoverPageMetadata
    elements: List[Any] = field(default_factory=list)
    table_of_contents: List[HeadingElement] = field(default_factory=list)


def slugify(text: str) -> str:
    """Generate an anchor-safe slug from heading text."""
    s = re.sub(r"[^\w\s-]", "", text).strip().lower()
    return re.sub(r"[-\s]+", "-", s) or "section"


def parse_markdown_to_model(
    markdown_content: str,
    repository_metadata: Optional[Dict[str, Any]] = None,
    document_content: Optional[Dict[str, Any]] = None,
    diagram_image_map: Optional[Dict[str, str]] = None,
) -> DocumentModel:
    """
    Parse canonical Markdown content into a structured DocumentModel.

    Args:
        markdown_content: Raw markdown text
        repository_metadata: Optional repo metadata dict (name, url, language, frameworks)
        document_content: Optional doc dict (model_used, token_usage, etc.)
        diagram_image_map: Optional mapping from diagram title/type -> local image path
    """
    repo_meta = repository_metadata or {}
    doc_content = document_content or {}
    diagram_images = diagram_image_map or {}

    # Extract metadata fields
    repo_name = repo_meta.get("name") or "Repository"
    repo_url = repo_meta.get("url") or "N/A"
    primary_lang = repo_meta.get("primary_language") or "Unknown"
    frameworks = repo_meta.get("frameworks") or []
    doc_mode = doc_content.get("documentation_mode") or "general"
    custom_prompt = doc_content.get("custom_prompt")
    model_used = doc_content.get("model_used") or "OpenRouter"
    usage = doc_content.get("token_usage", {})
    tokens_used = str(usage.get("total_tokens") or "N/A")

    # Extract title from first H1 if present
    doc_title = doc_content.get("title") or f"Project Documentation — {repo_name}"
    m_title = re.search(r"^#\s+(.+)$", markdown_content, re.MULTILINE)
    if m_title:
        doc_title = m_title.group(1).strip()

    cover_meta = CoverPageMetadata(
        title=doc_title,
        subtitle="Complete Technical Documentation & Architectural Specification",
        repository_name=repo_name,
        repository_url=repo_url,
        primary_language=primary_lang,
        frameworks=frameworks,
        documentation_mode=doc_mode.capitalize(),
        custom_prompt=custom_prompt,
        model_used=model_used,
        tokens_used=tokens_used,
    )

    # Use markdown-it-py to parse tokens
    md = MarkdownIt().enable("table").enable("strikethrough")
    tokens = md.parse(markdown_content)

    elements = []
    toc = []

    i = 0
    num_tokens = len(tokens)
    is_cover_table_skipped = False

    while i < num_tokens:
        token = tokens[i]

        # 1. Headings
        if token.type == "heading_open":
            level = int(token.tag[1])
            inline_token = tokens[i + 1] if i + 1 < num_tokens else None
            text = inline_token.content if inline_token else ""
            slug = slugify(text)
            heading = HeadingElement(level=level, text=text, slug=slug, raw=text)

            # Skip adding the very first H1 if it's the exact cover title
            if level == 1 and text == doc_title and i < 5:
                i += 3
                continue

            elements.append(heading)
            # Add to TOC if H1, H2, or H3
            if level in (1, 2, 3):
                toc.append(heading)
            i += 3  # heading_open, inline, heading_close
            continue

        # 2. Tables
        if token.type == "table_open":
            headers = []
            rows = []
            current_row = []
            alignments = []
            in_th = False
            in_td = False

            j = i + 1
            while j < num_tokens and tokens[j].type != "table_close":
                t = tokens[j]
                if t.type == "th_open":
                    in_th = True
                    # Check text-align attribute
                    align = "left"
                    if t.attrs and "style" in t.attrs:
                        if "center" in t.attrs["style"]:
                            align = "center"
                        elif "right" in t.attrs["style"]:
                            align = "right"
                    alignments.append(align)
                elif t.type == "th_close":
                    in_th = False
                elif t.type == "td_open":
                    in_td = True
                elif t.type == "td_close":
                    in_td = False
                elif t.type == "inline":
                    if in_th:
                        headers.append(t.content)
                    elif in_td:
                        current_row.append(t.content)
                elif t.type == "tr_close":
                    if current_row:
                        rows.append(current_row)
                        current_row = []
                j += 1

            # Skip the initial metadata table if it matches Field/Value and is near the top
            if not is_cover_table_skipped and headers == ["Field", "Value"] and i < 20:
                is_cover_table_skipped = True
                i = j + 1
                continue

            if headers or rows:
                elements.append(TableElement(headers=headers, rows=rows, alignments=alignments))
            i = j + 1
            continue

        # 3. Code blocks (Fenced)
        if token.type == "fence":
            lang = (token.info or "").strip().lower()
            code_text = token.content

            # Check if this is a Mermaid diagram fence
            if lang == "mermaid":
                # If preceding element was already a DiagramElement (e.g. from an image tag right above),
                # attach this source specification to it rather than creating a duplicate element.
                if elements and isinstance(elements[-1], DiagramElement):
                    elements[-1].source = code_text.strip()
                    i += 1
                    continue

                # Check if we have a matching rendered image
                img_path = None
                for key, path in diagram_images.items():
                    if key.lower() in code_text.lower() or key.lower() in (tokens[i - 2].content.lower() if i >= 2 and tokens[i - 2].type == "inline" else ""):
                        img_path = path
                        break
                # Default to first image if single diagram
                if not img_path and len(diagram_images) == 1:
                    img_path = list(diagram_images.values())[0]

                elements.append(DiagramElement(
                    title="System Diagram",
                    diagram_type="mermaid",
                    source=code_text.strip(),
                    image_path=img_path,
                ))
            else:
                elements.append(CodeElement(language=lang or "text", code=code_text.rstrip("\n")))
            i += 1
            continue

        # 4. Blockquotes & Callouts
        if token.type == "blockquote_open":
            bq_lines = []
            j = i + 1
            while j < num_tokens and tokens[j].type != "blockquote_close":
                if tokens[j].type == "inline":
                    bq_lines.append(tokens[j].content)
                j += 1
            full_bq_text = "\n".join(bq_lines)

            # Detect callout type
            kind = "note"
            title = "Note"
            clean_text = full_bq_text

            if re.search(r"\[!WARNING\]|⚠️\s*\**Warning\**", full_bq_text, re.IGNORECASE):
                kind = "warning"
                title = "Warning"
                clean_text = re.sub(r"^(\[!WARNING\]|⚠️\s*\**Warning\**[:\s]*)", "", full_bq_text, flags=re.IGNORECASE).strip()
            elif re.search(r"\[!TIP\]|💡\s*\**Tip\**", full_bq_text, re.IGNORECASE):
                kind = "tip"
                title = "Tip"
                clean_text = re.sub(r"^(\[!TIP\]|💡\s*\**Tip\**[:\s]*)", "", full_bq_text, flags=re.IGNORECASE).strip()
            elif re.search(r"\[!IMPORTANT\]|❗\s*\**Important\**", full_bq_text, re.IGNORECASE):
                kind = "important"
                title = "Important"
                clean_text = re.sub(r"^(\[!IMPORTANT\]|❗\s*\**Important\**[:\s]*)", "", full_bq_text, flags=re.IGNORECASE).strip()
            elif re.search(r"\[!NOTE\]|ℹ️\s*\**Note\**", full_bq_text, re.IGNORECASE):
                kind = "note"
                title = "Note"
                clean_text = re.sub(r"^(\[!NOTE\]|ℹ️\s*\**Note\**[:\s]*)", "", full_bq_text, flags=re.IGNORECASE).strip()

            elements.append(CalloutElement(kind=kind, title=title, text=clean_text))
            i = j + 1
            continue

        # 5. Lists (Unordered / Ordered)
        if token.type in ("bullet_list_open", "ordered_list_open"):
            is_ordered = (token.type == "ordered_list_open")
            close_type = "ordered_list_close" if is_ordered else "bullet_list_close"
            list_items = []
            j = i + 1
            while j < num_tokens and tokens[j].type != close_type:
                if tokens[j].type == "inline":
                    list_items.append(tokens[j].content)
                j += 1
            if list_items:
                elements.append(ListElement(ordered=is_ordered, items=list_items))
            i = j + 1
            continue

        # 6. Horizontal Rules
        if token.type == "hr":
            # Skip initial divider under cover header
            if i > 15:
                elements.append(HRElement())
            i += 1
            continue

        # 7. Paragraphs
        if token.type == "paragraph_open":
            inline_token = tokens[i + 1] if i + 1 < num_tokens else None
            p_text = inline_token.content if inline_token else ""

            # Check if this paragraph contains an image markdown ![Title](url)
            m_img = re.match(r"^!\[(.*?)\]\((.*?)\)$", p_text.strip())
            if m_img:
                img_title = m_img.group(1) or "Diagram"
                img_url = m_img.group(2)
                local_img = (
                    diagram_images.get(img_title)
                    or diagram_images.get(img_url)
                    or diagram_images.get(img_title.lower())
                    or diagram_images.get("default")
                )
                elements.append(DiagramElement(
                    title=img_title,
                    diagram_type="diagram",
                    source="",
                    image_path=local_img,
                    render_url=img_url,
                ))
                i += 3
                continue

            if p_text.strip():
                elements.append(ParagraphElement(text=p_text, raw=p_text))
            i += 3  # paragraph_open, inline, paragraph_close
            continue

        i += 1

    return DocumentModel(
        metadata=cover_meta,
        elements=elements,
        table_of_contents=toc,
    )

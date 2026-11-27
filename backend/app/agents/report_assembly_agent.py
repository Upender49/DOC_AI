"""
DocAI Agent 6: Report Assembly Agent

Assembles document sections, diagrams, and metadata into final documents.
Exports to PDF (ReportLab), DOCX (python-docx), and Markdown using high-fidelity
design pipelines.
"""
import logging
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import Dict, Any, List, Optional, Union

from app.core.config import settings
from app.core.exceptions import ExportError

logger = logging.getLogger(__name__)


def _utcnow_str() -> str:
    return datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M UTC")


class ReportAssemblyAgent:
    """
    Agent 6: Report Assembly Agent

    Responsibilities:
    - Assemble document sections in order
    - Inject diagrams and download high-resolution render PNGs
    - Add title page, metadata, generation timestamp
    - Parse into typed DocumentModel for structured typography
    - Export to publication-grade PDF, DOCX, and Markdown
    - Verify output files are non-empty
    - Return download references
    """

    async def assemble_and_export(
        self,
        document_content: Dict[str, Any],
        diagrams: List[Dict[str, Any]],
        repository_metadata: Dict[str, Any],
        output_formats: List[str],
        document_id: str,
    ) -> Dict[str, str]:
        """
        Assemble and export the document.

        Args:
            document_content: Output from DocumentationAgent.generate()
            diagrams: Output from DiagramAgent.generate_diagrams()
            repository_metadata: Repository info
            output_formats: List of "pdf", "docx", "markdown"
            document_id: Unique document identifier for filenames

        Returns: Dict mapping format -> file path
        """
        output_paths = {}
        documents_dir = settings.get_documents_path()
        doc_dir = documents_dir / document_id
        doc_dir.mkdir(parents=True, exist_ok=True)

        # Build full markdown content
        content = document_content.get("content", "")
        title = document_content.get("title", "Project Documentation")
        doc_type = document_content.get("document_type", "project_documentation")
        repo_name = repository_metadata.get("name", "Unknown")
        repo_url = repository_metadata.get("url", "N/A")

        # Prepend title page and metadata
        header = self._build_header(title, repo_name, repo_url, document_content)

        # Append warning if present
        warning = document_content.get("warning")
        warning_block = f"\n\n> ⚠️ **Note:** {warning}\n" if warning else ""

        # Append diagrams
        from app.agents.diagram_agent import DiagramAgent
        diagram_agent = DiagramAgent()
        diagram_section = diagram_agent.format_diagrams_for_document(diagrams)

        full_content = f"{header}\n\n{content}{warning_block}{diagram_section}"

        # Download rendered diagram images locally so PDF & DOCX can embed them
        diagram_image_map: Dict[str, str] = {}
        if diagrams:
            try:
                import httpx
                for idx, diag in enumerate(diagrams):
                    render_url = diag.get("render_url")
                    title_d = diag.get("title", f"Diagram_{idx+1}")
                    dtype = diag.get("diagram_type", f"type_{idx+1}")
                    if render_url and render_url.startswith("http"):
                        png_path = doc_dir / f"diagram_{idx+1}.png"
                        try:
                            async with httpx.AsyncClient(timeout=8.0, follow_redirects=True) as client:
                                resp = await client.get(render_url)
                                if resp.status_code == 200 and len(resp.content) > 64:
                                    png_path.write_bytes(resp.content)
                                    diagram_image_map[title_d] = str(png_path)
                                    diagram_image_map[dtype] = str(png_path)
                                    diagram_image_map[render_url] = str(png_path)
                                    if "default" not in diagram_image_map:
                                        diagram_image_map["default"] = str(png_path)
                                    logger.info("Downloaded diagram image to: %s", png_path)
                        except Exception as exc:
                            logger.warning("Could not download diagram from %s: %s", render_url, exc)
            except Exception as exc:
                logger.warning("Diagram download subsystem encountered an error: %s", exc)

        # Parse canonical markdown to structured DocumentModel
        from app.document_generation.markdown_parser import parse_markdown_to_model
        doc_model = parse_markdown_to_model(
            markdown_content=full_content,
            repository_metadata=repository_metadata,
            document_content=document_content,
            diagram_image_map=diagram_image_map,
        )

        # --- Export Markdown ---
        if "markdown" in output_formats:
            md_path = doc_dir / f"{doc_type}.md"
            try:
                md_path.write_text(full_content, encoding="utf-8")
                if md_path.stat().st_size > 0:
                    output_paths["markdown"] = str(md_path)
                    logger.info("Markdown exported: %s", md_path)
            except Exception as exc:
                logger.error("Markdown export failed: %s", exc)

        # --- Export DOCX ---
        if "docx" in output_formats:
            docx_path = doc_dir / f"{doc_type}.docx"
            try:
                self._export_docx(doc_model, docx_path)
                if docx_path.exists() and docx_path.stat().st_size > 0:
                    output_paths["docx"] = str(docx_path)
                    logger.info("DOCX exported: %s", docx_path)
            except Exception as exc:
                logger.error("DOCX export failed: %s", exc)

        # --- Export PDF ---
        if "pdf" in output_formats:
            pdf_path = doc_dir / f"{doc_type}.pdf"
            try:
                self._export_pdf(doc_model, pdf_path)
                if pdf_path.exists() and pdf_path.stat().st_size > 0:
                    output_paths["pdf"] = str(pdf_path)
                    logger.info("PDF exported: %s", pdf_path)
            except Exception as exc:
                logger.error("PDF export failed: %s", exc)

        return output_paths

    def _build_header(
        self,
        title: str,
        repo_name: str,
        repo_url: str,
        document_content: Dict[str, Any],
    ) -> str:
        model = document_content.get("model_used", "N/A")
        usage = document_content.get("token_usage", {})
        tokens = usage.get("total_tokens", "N/A")
        return f"""# {title}

| Field | Value |
|-------|-------|
| Repository | [{repo_name}]({repo_url}) |
| Generated | {_utcnow_str()} |
| Model | {model} |
| Tokens Used | {tokens} |

---
"""

    def _export_docx(
        self,
        content_or_model: Any,
        title_or_path: Any,
        output_path: Optional[Path] = None,
    ) -> None:
        """
        Export DocumentModel or Markdown content to DOCX using DOCXExporter.
        Supports both _export_docx(model, docx_path) and legacy _export_docx(content, title, docx_path).
        """
        from app.document_generation.docx_exporter import DOCXExporter
        from app.document_generation.markdown_parser import DocumentModel, parse_markdown_to_model

        if isinstance(content_or_model, DocumentModel):
            model = content_or_model
            target_path = output_path if output_path is not None else title_or_path
        else:
            if output_path is not None:
                target_path = output_path
                title = str(title_or_path)
            else:
                target_path = title_or_path
                title = "Document"
            model = parse_markdown_to_model(str(content_or_model), document_content={"title": title})

        exporter = DOCXExporter(Path(target_path))
        exporter.export(model)

    def _export_pdf(
        self,
        content_or_model: Any,
        title_or_path: Any,
        output_path: Optional[Path] = None,
    ) -> None:
        """
        Export DocumentModel or Markdown content to PDF using PDFExporter.
        Supports both _export_pdf(model, pdf_path) and legacy _export_pdf(content, title, pdf_path).
        """
        from app.document_generation.pdf_exporter import PDFExporter
        from app.document_generation.markdown_parser import DocumentModel, parse_markdown_to_model

        if isinstance(content_or_model, DocumentModel):
            model = content_or_model
            target_path = output_path if output_path is not None else title_or_path
        else:
            if output_path is not None:
                target_path = output_path
                title = str(title_or_path)
            else:
                target_path = title_or_path
                title = "Document"
            model = parse_markdown_to_model(str(content_or_model), document_content={"title": title})

        exporter = PDFExporter(Path(target_path))
        exporter.export(model)

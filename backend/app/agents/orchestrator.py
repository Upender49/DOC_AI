"""
DocAI Orchestrator

Coordinates the six-agent pipeline for analysis and document generation.
Runs as async background tasks, reporting status via SQLite.
"""
import asyncio
import logging
from pathlib import Path
from typing import List, Dict, Any, Optional
from sqlalchemy.orm import Session

from app.agents.repository_analysis_agent import RepositoryAnalysisAgent
from app.agents.knowledge_base_agent import KnowledgeBaseAgent
from app.agents.retrieval_agent import RetrievalAgent
from app.agents.documentation_agent import DocumentationAgent
from app.agents.diagram_agent import DiagramAgent
from app.agents.report_assembly_agent import ReportAssemblyAgent
from app.database.db import SessionLocal
from app.database import sqlite_repository as db_ops
from app.core.exceptions import DocAIError

logger = logging.getLogger(__name__)


class Orchestrator:
    """
    Coordinates the multi-agent documentation pipeline.

    Analysis Pipeline:
    1. Repository Analysis Agent (validate, clone, detect)
    2. Knowledge Base Agent (parse, embed, index)

    Generation Pipeline:
    3. Retrieval Agent (retrieve evidence)
    4. Documentation Agent (generate content)
    5. Diagram Agent (generate diagrams)
    6. Report Assembly Agent (export PDF/DOCX/MD)
    """

    # ------------------------------------------------------------------ #
    # Analysis Pipeline
    # ------------------------------------------------------------------ #

    async def run_analysis(
        self, job_id: str, repository_id: str, url: str
    ) -> None:
        """Run the full analysis pipeline as a background task."""
        db = SessionLocal()
        try:
            await self._run_analysis_inner(db, job_id, repository_id, url)
        except Exception as exc:
            logger.error("Analysis job %s failed: %s", job_id, exc, exc_info=True)
            try:
                db_ops.update_job_status(
                    db, job_id, "failed",
                    error_message=f"{type(exc).__name__}: {str(exc)[:500]}"
                )
                db_ops.update_repository(db, repository_id, status="failed",
                                         error_message=str(exc)[:500])
            except Exception:
                pass
        finally:
            db.close()

    async def _run_analysis_inner(
        self, db: Session, job_id: str, repository_id: str, url: str
    ) -> None:
        async def update(status: str, message: str):
            db_ops.update_job_status(db, job_id, status, progress_message=message)
            logger.info("[Job:%s] %s — %s", job_id, status, message)

        # Agent 1: Repository Analysis
        await update("cloning", "Cloning and analyzing repository...")
        analysis_agent = RepositoryAnalysisAgent()
        report = await analysis_agent.analyze(
            url=url,
            repository_id=repository_id,
            progress_callback=lambda s, m: update(s, m),
        )

        # Update repository record with analysis results
        db_ops.update_repository(
            db, repository_id,
            clone_path=report.clone_path,
            primary_language=report.primary_language,
            languages=report.languages,
            frameworks=report.frameworks,
            dependency_manifests=report.dependency_manifests,
            entry_points=report.entry_points,
            file_count=report.file_count,
            total_size_bytes=report.total_size_bytes,
            status="indexing",
        )

        # Agent 2: Knowledge Base
        await update("indexing", f"Building knowledge base from {report.file_count} files...")
        kb_agent = KnowledgeBaseAgent()
        kb_result = await kb_agent.build(
            report=report,
            progress_callback=lambda s, m: update(s, m),
        )

        # Persist knowledge base metadata
        db_ops.create_or_update_knowledge_base(
            db,
            repository_id=repository_id,
            index_path=kb_result.get("index_path") or "",
            metadata_path=kb_result.get("metadata_path") or "",
            chunk_count=kb_result.get("chunk_count", 0),
            embedding_model=kb_result.get("embedding_model", ""),
            embedding_dimension=kb_result.get("embedding_dimension", 384),
        )

        db_ops.update_repository(db, repository_id, status="ready")
        db_ops.update_job_status(
            db, job_id, "completed",
            progress_message=f"Analysis complete. {kb_result.get('chunk_count', 0)} chunks indexed.",
            result_data=report.to_dict(),
        )
        logger.info("Analysis job %s completed successfully.", job_id)

    # ------------------------------------------------------------------ #
    # Generation Pipeline
    # ------------------------------------------------------------------ #

    async def run_unified_generation(
        self,
        job_id: str,
        repository_id: str,
        document_id: str,
        documentation_mode: str = "general",
        custom_prompt: Optional[str] = None,
        output_formats: Optional[List[str]] = None,
    ) -> None:
        """Run the single unified project documentation pipeline."""
        output_formats = output_formats or ["pdf", "docx", "markdown"]
        db = SessionLocal()
        try:
            await self._run_unified_generation_inner(
                db, job_id, repository_id, document_id, documentation_mode, custom_prompt, output_formats
            )
        except Exception as exc:
            logger.error("Unified generation job %s failed: %s", job_id, exc, exc_info=True)
            try:
                db_ops.update_job_status(
                    db, job_id, "failed",
                    error_message=f"{type(exc).__name__}: {str(exc)[:500]}"
                )
                db_ops.update_document(
                    db, document_id, status="failed",
                    error_message=str(exc)[:300]
                )
            except Exception:
                pass
        finally:
            db.close()

    async def _run_unified_generation_inner(
        self,
        db: Session,
        job_id: str,
        repository_id: str,
        document_id: str,
        documentation_mode: str,
        custom_prompt: Optional[str],
        output_formats: List[str],
    ) -> None:
        async def update(status: str, message: str):
            db_ops.update_job_status(db, job_id, status, progress_message=message)
            logger.info("[Job:%s] %s — %s", job_id, status, message)

        repo = db_ops.get_repository(db, repository_id)
        if not repo:
            raise DocAIError(f"Repository {repository_id} not found.")

        if repo.status != "ready":
            raise DocAIError(
                f"Repository is not ready for generation (status: {repo.status}). "
                "Complete analysis first."
            )

        repository_metadata = {
            "name": repo.name,
            "url": repo.url,
            "primary_language": repo.primary_language,
            "languages": repo.languages or {},
            "frameworks": repo.frameworks or [],
        }

        retrieval_agent = RetrievalAgent(repository_id)
        documentation_agent = DocumentationAgent()
        diagram_agent = DiagramAgent()
        assembly_agent = ReportAssemblyAgent()

        await update("generating", "Synthesizing unified project documentation...")
        db_ops.update_document(db, document_id, status="generating")

        # 1. Retrieve unified evidence (Mode A or Mode B augmented)
        await update("generating", "Retrieving codebase evidence...")
        evidence = await retrieval_agent.retrieve_for_unified_documentation(
            repository_metadata=repository_metadata,
            custom_prompt=custom_prompt if documentation_mode == "custom" else None,
        )

        # 2. Generate unified documentation content
        await update("generating", "Generating comprehensive documentation...")
        doc_content = await documentation_agent.generate_unified(
            evidence=evidence,
            repository_name=repo.name,
            documentation_mode=documentation_mode,
            custom_prompt=custom_prompt,
        )

        # 3. Generate architectural diagrams
        await update("generating", "Synthesizing architectural diagrams...")
        diagrams = await diagram_agent.generate_diagrams(
            document_type="project_documentation",
            evidence=evidence,
            repository_name=repo.name,
        )

        # 4. Assemble and export to specified formats
        await update("generating", "Assembling document files (PDF, DOCX, Markdown)...")
        output_paths = await assembly_agent.assemble_and_export(
            document_content=doc_content,
            diagrams=diagrams,
            repository_metadata=repository_metadata,
            output_formats=output_formats,
            document_id=document_id,
        )

        # 5. Finalize document record
        update_kwargs = {"status": "completed"}
        if "pdf" in output_paths:
            update_kwargs["pdf_path"] = output_paths["pdf"]
        if "docx" in output_paths:
            update_kwargs["docx_path"] = output_paths["docx"]
        if "markdown" in output_paths:
            update_kwargs["markdown_path"] = output_paths["markdown"]

        word_count = len(doc_content.get("content", "").split())
        update_kwargs["word_count"] = word_count

        warning = doc_content.get("warning")
        if warning:
            update_kwargs["error_message"] = warning

        db_ops.update_document(db, document_id, **update_kwargs)
        status_msg = "Unified project documentation generated successfully."
        db_ops.update_job_status(db, job_id, "completed", progress_message=status_msg)
        logger.info("Unified generation job %s completed.", job_id)

    async def run_generation(
        self,
        job_id: str,
        repository_id: str,
        document_types: List[str],
        output_formats: List[str],
        document_ids: Dict[str, str],  # doc_type -> document_id
    ) -> None:
        """Legacy document generation pipeline as a background task."""
        db = SessionLocal()
        try:
            await self._run_generation_inner(
                db, job_id, repository_id, document_types, output_formats, document_ids
            )
        except Exception as exc:
            logger.error("Generation job %s failed: %s", job_id, exc, exc_info=True)
            try:
                db_ops.update_job_status(
                    db, job_id, "failed",
                    error_message=f"{type(exc).__name__}: {str(exc)[:500]}"
                )
                # Mark all pending documents as failed
                for doc_type, doc_id in document_ids.items():
                    db_ops.update_document(db, doc_id, status="failed",
                                           error_message=str(exc)[:300])
            except Exception:
                pass
        finally:
            db.close()

    async def _run_generation_inner(
        self,
        db: Session,
        job_id: str,
        repository_id: str,
        document_types: List[str],
        output_formats: List[str],
        document_ids: Dict[str, str],
    ) -> None:
        async def update(status: str, message: str):
            db_ops.update_job_status(db, job_id, status, progress_message=message)

        # Get repository metadata
        repo = db_ops.get_repository(db, repository_id)
        if not repo:
            raise DocAIError(f"Repository {repository_id} not found.")

        if repo.status != "ready":
            raise DocAIError(
                f"Repository is not ready for generation (status: {repo.status}). "
                "Complete analysis first."
            )

        repository_metadata = {
            "name": repo.name,
            "url": repo.url,
            "primary_language": repo.primary_language,
            "languages": repo.languages or {},
            "frameworks": repo.frameworks or [],
        }

        # Initialize shared agents
        retrieval_agent = RetrievalAgent(repository_id)
        documentation_agent = DocumentationAgent()
        diagram_agent = DiagramAgent()
        assembly_agent = ReportAssemblyAgent()

        await update("generating", f"Generating {len(document_types)} documents...")

        generated_count = 0
        failed_count = 0

        for doc_type in document_types:
            doc_id = document_ids.get(doc_type)
            if not doc_id:
                continue

            await update("generating", f"Generating {doc_type.upper()}...")
            db_ops.update_document(db, doc_id, status="generating")

            try:
                # Agent 3: Retrieve evidence
                evidence = await retrieval_agent.retrieve_for_document(
                    document_type=doc_type,
                    repository_metadata=repository_metadata,
                )

                # Agent 4: Generate document content
                doc_content = await documentation_agent.generate(
                    document_type=doc_type,
                    evidence=evidence,
                    repository_name=repo.name,
                )

                # Agent 5: Generate diagrams
                diagrams = await diagram_agent.generate_diagrams(
                    document_type=doc_type,
                    evidence=evidence,
                    repository_name=repo.name,
                )

                # Agent 6: Assemble and export
                output_paths = await assembly_agent.assemble_and_export(
                    document_content=doc_content,
                    diagrams=diagrams,
                    repository_metadata=repository_metadata,
                    output_formats=output_formats,
                    document_id=doc_id,
                )

                # Update document record
                update_kwargs = {"status": "completed"}
                if "pdf" in output_paths:
                    update_kwargs["pdf_path"] = output_paths["pdf"]
                if "docx" in output_paths:
                    update_kwargs["docx_path"] = output_paths["docx"]
                if "markdown" in output_paths:
                    update_kwargs["markdown_path"] = output_paths["markdown"]

                word_count = len(doc_content.get("content", "").split())
                update_kwargs["word_count"] = word_count

                warning = doc_content.get("warning")
                if warning:
                    update_kwargs["error_message"] = warning

                db_ops.update_document(db, doc_id, **update_kwargs)
                generated_count += 1
                logger.info("Document %s (%s) generated successfully.", doc_id, doc_type)

            except Exception as exc:
                logger.error("Failed to generate %s: %s", doc_type, exc, exc_info=True)
                db_ops.update_document(db, doc_id, status="failed",
                                       error_message=str(exc)[:500])
                failed_count += 1
                continue

        status_msg = (
            f"Generation complete: {generated_count} succeeded, {failed_count} failed."
        )
        final_status = "completed" if failed_count == 0 else (
            "completed" if generated_count > 0 else "failed"
        )
        db_ops.update_job_status(db, job_id, final_status, progress_message=status_msg)
        logger.info("Generation job %s: %s", job_id, status_msg)


# Module-level singleton
_orchestrator: Optional[Orchestrator] = None


def get_orchestrator() -> Orchestrator:
    global _orchestrator
    if _orchestrator is None:
        _orchestrator = Orchestrator()
    return _orchestrator

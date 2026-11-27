"""DocAI SQLite Repository — Database operations layer"""
import uuid
from datetime import datetime, timezone
from typing import Optional, List, Any, Dict
from sqlalchemy.orm import Session
from sqlalchemy import select, update
from app.database.models import Repository, Job, Document, KnowledgeBase
from app.core.logging_config import get_logger

logger = get_logger(__name__)


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


# ------------------------------------------------------------------ #
# Repository CRUD
# ------------------------------------------------------------------ #

def create_repository(db: Session, url: str, name: str, owner: Optional[str] = None) -> Repository:
    repo = Repository(
        id=str(uuid.uuid4()),
        url=url,
        name=name,
        owner=owner,
        status="pending",
    )
    db.add(repo)
    db.commit()
    db.refresh(repo)
    return repo


def get_repository(db: Session, repository_id: str) -> Optional[Repository]:
    return db.get(Repository, repository_id)


def get_repository_by_url(db: Session, url: str) -> Optional[Repository]:
    stmt = select(Repository).where(Repository.url == url)
    return db.execute(stmt).scalar_one_or_none()


def list_repositories(db: Session, skip: int = 0, limit: int = 50) -> List[Repository]:
    stmt = select(Repository).order_by(Repository.created_at.desc()).offset(skip).limit(limit)
    return list(db.execute(stmt).scalars().all())


def update_repository(db: Session, repository_id: str, **kwargs) -> Optional[Repository]:
    kwargs["updated_at"] = _utcnow()
    stmt = update(Repository).where(Repository.id == repository_id).values(**kwargs)
    db.execute(stmt)
    db.commit()
    return db.get(Repository, repository_id)


def delete_repository(db: Session, repository_id: str) -> bool:
    repo = db.get(Repository, repository_id)
    if repo:
        db.delete(repo)
        db.commit()
        return True
    return False


def count_repositories(db: Session) -> int:
    return db.query(Repository).count()


# ------------------------------------------------------------------ #
# Job CRUD
# ------------------------------------------------------------------ #

def create_job(db: Session, job_type: str, repository_id: Optional[str] = None) -> Job:
    job = Job(
        id=str(uuid.uuid4()),
        repository_id=repository_id,
        job_type=job_type,
        status="queued",
    )
    db.add(job)
    db.commit()
    db.refresh(job)
    return job


def get_job(db: Session, job_id: str) -> Optional[Job]:
    return db.get(Job, job_id)


def update_job_status(
    db: Session,
    job_id: str,
    status: str,
    progress_message: Optional[str] = None,
    error_message: Optional[str] = None,
    result_data: Optional[Dict] = None,
) -> Optional[Job]:
    values: Dict[str, Any] = {"status": status, "updated_at": _utcnow()}
    if progress_message is not None:
        values["progress_message"] = progress_message
    if error_message is not None:
        values["error_message"] = error_message
    if result_data is not None:
        values["result_data"] = result_data
    if status in ("completed", "failed"):
        values["completed_at"] = _utcnow()
    stmt = update(Job).where(Job.id == job_id).values(**values)
    db.execute(stmt)
    db.commit()
    return db.get(Job, job_id)


def list_jobs_for_repository(db: Session, repository_id: str) -> List[Job]:
    stmt = select(Job).where(Job.repository_id == repository_id).order_by(Job.created_at.desc())
    return list(db.execute(stmt).scalars().all())


# ------------------------------------------------------------------ #
# Document CRUD
# ------------------------------------------------------------------ #

def create_document(
    db: Session,
    repository_id: str,
    document_type: str,
    title: str,
    job_id: Optional[str] = None,
    documentation_mode: Optional[str] = None,
    custom_prompt: Optional[str] = None,
) -> Document:
    doc = Document(
        id=str(uuid.uuid4()),
        repository_id=repository_id,
        job_id=job_id,
        document_type=document_type,
        title=title,
        status="pending",
        documentation_mode=documentation_mode,
        custom_prompt=custom_prompt,
    )
    db.add(doc)
    db.commit()
    db.refresh(doc)
    return doc


def get_document(db: Session, document_id: str) -> Optional[Document]:
    return db.get(Document, document_id)


def update_document(db: Session, document_id: str, **kwargs) -> Optional[Document]:
    kwargs["updated_at"] = _utcnow()
    stmt = update(Document).where(Document.id == document_id).values(**kwargs)
    db.execute(stmt)
    db.commit()
    return db.get(Document, document_id)


def list_documents(db: Session, skip: int = 0, limit: int = 50) -> List[Document]:
    stmt = select(Document).order_by(Document.created_at.desc()).offset(skip).limit(limit)
    return list(db.execute(stmt).scalars().all())


def list_documents_for_repository(db: Session, repository_id: str) -> List[Document]:
    stmt = select(Document).where(Document.repository_id == repository_id).order_by(Document.created_at.desc())
    return list(db.execute(stmt).scalars().all())


def count_documents(db: Session) -> int:
    return db.query(Document).count()


# ------------------------------------------------------------------ #
# Knowledge Base CRUD
# ------------------------------------------------------------------ #

def create_or_update_knowledge_base(
    db: Session,
    repository_id: str,
    index_path: str,
    metadata_path: str,
    chunk_count: int,
    embedding_model: str,
    embedding_dimension: int,
) -> KnowledgeBase:
    kb = db.execute(
        select(KnowledgeBase).where(KnowledgeBase.repository_id == repository_id)
    ).scalar_one_or_none()

    if kb:
        kb.index_path = index_path
        kb.metadata_path = metadata_path
        kb.chunk_count = chunk_count
        kb.embedding_model = embedding_model
        kb.embedding_dimension = embedding_dimension
        kb.updated_at = _utcnow()
    else:
        kb = KnowledgeBase(
            id=str(uuid.uuid4()),
            repository_id=repository_id,
            index_path=index_path,
            metadata_path=metadata_path,
            chunk_count=chunk_count,
            embedding_model=embedding_model,
            embedding_dimension=embedding_dimension,
        )
        db.add(kb)

    db.commit()
    db.refresh(kb)
    return kb


def get_knowledge_base(db: Session, repository_id: str) -> Optional[KnowledgeBase]:
    return db.execute(
        select(KnowledgeBase).where(KnowledgeBase.repository_id == repository_id)
    ).scalar_one_or_none()

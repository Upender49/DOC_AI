"""DocAI SQLAlchemy Database Models"""
import uuid
from datetime import datetime, timezone
from typing import Optional
from sqlalchemy import (
    Column, String, Integer, Float, Boolean, DateTime, Text, JSON,
    ForeignKey, create_engine, event
)
from sqlalchemy.orm import DeclarativeBase, relationship, Session
from sqlalchemy.pool import StaticPool


def _utcnow() -> datetime:
    return datetime.now(timezone.utc)


class Base(DeclarativeBase):
    pass


class Repository(Base):
    """Stores metadata about analyzed GitHub repositories."""
    __tablename__ = "repositories"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    url = Column(String, nullable=False, unique=True, index=True)
    name = Column(String, nullable=False)
    owner = Column(String, nullable=True)
    description = Column(Text, nullable=True)
    clone_path = Column(String, nullable=True)
    primary_language = Column(String, nullable=True)
    languages = Column(JSON, nullable=True)       # {"Python": 70, "JS": 30}
    frameworks = Column(JSON, nullable=True)       # ["FastAPI", "React"]
    dependency_manifests = Column(JSON, nullable=True)  # ["requirements.txt"]
    entry_points = Column(JSON, nullable=True)     # ["main.py"]
    api_routes = Column(JSON, nullable=True)       # [{"path": "/health", ...}]
    file_count = Column(Integer, default=0)
    total_size_bytes = Column(Integer, default=0)
    status = Column(String, default="pending")     # pending/analyzing/ready/failed
    error_message = Column(Text, nullable=True)
    created_at = Column(DateTime, default=_utcnow)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)

    jobs = relationship("Job", back_populates="repository", cascade="all, delete-orphan")
    documents = relationship("Document", back_populates="repository", cascade="all, delete-orphan")
    knowledge_base = relationship("KnowledgeBase", back_populates="repository",
                                  uselist=False, cascade="all, delete-orphan")


class Job(Base):
    """Tracks background processing jobs."""
    __tablename__ = "jobs"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    repository_id = Column(String, ForeignKey("repositories.id"), nullable=True, index=True)
    job_type = Column(String, nullable=False)   # analysis / generation
    status = Column(String, default="queued")   # queued/cloning/parsing/indexing/generating/completed/failed
    progress_message = Column(String, nullable=True)
    error_message = Column(Text, nullable=True)
    result_data = Column(JSON, nullable=True)
    created_at = Column(DateTime, default=_utcnow)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)
    completed_at = Column(DateTime, nullable=True)

    repository = relationship("Repository", back_populates="jobs")
    documents = relationship("Document", back_populates="job")


class Document(Base):
    """Generated documentation artifacts."""
    __tablename__ = "documents"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    repository_id = Column(String, ForeignKey("repositories.id"), nullable=False, index=True)
    job_id = Column(String, ForeignKey("jobs.id"), nullable=True)
    document_type = Column(String, nullable=False)  # 'project_documentation' for unified docs; legacy: srs/sdd/api_reference/architecture/deployment/readme
    title = Column(String, nullable=False)
    pdf_path = Column(String, nullable=True)
    docx_path = Column(String, nullable=True)
    markdown_path = Column(String, nullable=True)
    status = Column(String, default="pending")  # pending/generating/completed/failed
    error_message = Column(Text, nullable=True)
    page_count = Column(Integer, nullable=True)
    word_count = Column(Integer, nullable=True)
    doc_metadata = Column(JSON, nullable=True)
    documentation_mode = Column(String, nullable=True, default='general')  # 'general' or 'custom'
    custom_prompt = Column(Text, nullable=True)  # user's custom prompt for 'custom' mode
    created_at = Column(DateTime, default=_utcnow)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)

    repository = relationship("Repository", back_populates="documents")
    job = relationship("Job", back_populates="documents")


class KnowledgeBase(Base):
    """FAISS index metadata for a repository."""
    __tablename__ = "knowledge_bases"

    id = Column(String, primary_key=True, default=lambda: str(uuid.uuid4()))
    repository_id = Column(String, ForeignKey("repositories.id"), nullable=False, unique=True)
    index_path = Column(String, nullable=True)
    metadata_path = Column(String, nullable=True)
    chunk_count = Column(Integer, default=0)
    embedding_model = Column(String, nullable=True)
    embedding_dimension = Column(Integer, nullable=True)
    created_at = Column(DateTime, default=_utcnow)
    updated_at = Column(DateTime, default=_utcnow, onupdate=_utcnow)

    repository = relationship("Repository", back_populates="knowledge_base")


def create_db_engine(database_url: str):
    """Create a SQLAlchemy engine with appropriate settings."""
    connect_args = {}
    if database_url.startswith("sqlite"):
        connect_args = {"check_same_thread": False}
        engine = create_engine(
            database_url,
            connect_args=connect_args,
            poolclass=StaticPool,
        )
        # Enable WAL mode for better concurrent access
        @event.listens_for(engine, "connect")
        def set_sqlite_pragma(dbapi_connection, connection_record):
            cursor = dbapi_connection.cursor()
            cursor.execute("PRAGMA journal_mode=WAL")
            cursor.execute("PRAGMA foreign_keys=ON")
            cursor.close()
    else:
        engine = create_engine(database_url)
    return engine


def init_db(engine) -> None:
    """Create all tables if they don't exist and run non-destructive migrations."""
    Base.metadata.create_all(bind=engine)

    # SQLite migration: ensure new columns exist in existing documents table
    try:
        with engine.connect() as conn:
            # Check existing columns in documents table
            result = conn.exec_driver_sql("PRAGMA table_info(documents)")
            columns = [row[1] for row in result.fetchall()]

            if "documentation_mode" not in columns:
                conn.exec_driver_sql("ALTER TABLE documents ADD COLUMN documentation_mode VARCHAR DEFAULT 'general'")
            if "custom_prompt" not in columns:
                conn.exec_driver_sql("ALTER TABLE documents ADD COLUMN custom_prompt TEXT")
            conn.commit()
    except Exception as exc:
        # Ignore errors if table doesn't exist or already migrated
        pass

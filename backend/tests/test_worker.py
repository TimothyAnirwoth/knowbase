from uuid import uuid4

import pytest
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.db.base import Base
from app.models import Document, DocumentProcessingJob, KnowledgeBase, User
from app.worker import MAX_ATTEMPTS, run_job

TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"


@pytest.fixture
async def worker_session_factory():
    engine = create_async_engine(TEST_DATABASE_URL)
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)
    factory = async_sessionmaker(engine, expire_on_commit=False)
    yield factory
    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.drop_all)
    await engine.dispose()


async def create_processing_job(session_factory, *, attempts=1):
    async with session_factory() as session:
        user = User(
            email=f"{uuid4()}@example.com",
            full_name="Worker Test",
            password_hash="not-a-real-password-hash",
        )
        knowledge_base = KnowledgeBase(owner=user, name="Test knowledge base")
        document = Document(
            knowledge_base=knowledge_base,
            original_filename="guide.txt",
            storage_key="test/guide.txt",
            content_type="text/plain",
            extension="txt",
            size_bytes=12,
            sha256="a" * 64,
            status="processing",
        )
        session.add(document)
        await session.flush()
        job = DocumentProcessingJob(
            document_id=document.id,
            status="processing",
            attempts=attempts,
        )
        session.add(job)
        await session.commit()
        return job.id, document.id


@pytest.mark.asyncio
async def test_worker_marks_successful_job_completed(
    worker_session_factory, monkeypatch
):
    job_id, document_id = await create_processing_job(worker_session_factory)

    async def succeed(session, storage, document):
        document.status = "ready"
        await session.commit()

    monkeypatch.setattr("app.worker.process_document_content", succeed)
    async with worker_session_factory() as session:
        await run_job(job_id, session)

    async with worker_session_factory() as session:
        job = await session.get(DocumentProcessingJob, job_id)
        document = await session.get(Document, document_id)
        assert job.status == "completed"
        assert job.error_message is None
        assert job.finished_at is not None
        assert document.status == "ready"


@pytest.mark.asyncio
async def test_worker_requeues_failure_before_max_attempts(
    worker_session_factory, monkeypatch
):
    job_id, document_id = await create_processing_job(
        worker_session_factory, attempts=MAX_ATTEMPTS - 1
    )

    async def fail(session, storage, document):
        raise RuntimeError("private processing detail")

    monkeypatch.setattr("app.worker.process_document_content", fail)
    async with worker_session_factory() as session:
        await run_job(job_id, session)

    async with worker_session_factory() as session:
        job = await session.get(DocumentProcessingJob, job_id)
        document = await session.get(Document, document_id)
        assert job.status == "queued"
        assert job.error_message == "Document processing failed. Check the file and try again."
        assert document.status == "processing"
        assert document.error_message is None


@pytest.mark.asyncio
async def test_worker_marks_document_failed_after_max_attempts(
    worker_session_factory, monkeypatch
):
    job_id, document_id = await create_processing_job(
        worker_session_factory, attempts=MAX_ATTEMPTS
    )

    async def fail(session, storage, document):
        raise RuntimeError("private processing detail")

    monkeypatch.setattr("app.worker.process_document_content", fail)
    async with worker_session_factory() as session:
        await run_job(job_id, session)

    async with worker_session_factory() as session:
        job = await session.get(DocumentProcessingJob, job_id)
        document = await session.get(Document, document_id)
        assert job.status == "failed"
        assert job.finished_at is not None
        assert document.status == "failed"
        assert document.error_message == job.error_message
        assert "private processing detail" not in job.error_message

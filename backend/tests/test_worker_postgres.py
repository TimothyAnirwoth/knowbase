import asyncio
import os
from datetime import UTC, datetime, timedelta
from uuid import uuid4

import pytest
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.db.base import Base
from app.models import Document, DocumentProcessingJob, KnowledgeBase, User
from app.worker import claim_next_job


@pytest.fixture
async def postgres_session_factory():
    database_url = os.getenv("DATABASE_URL")
    if not database_url or not database_url.startswith("postgresql+asyncpg://"):
        pytest.skip("PostgreSQL integration tests require DATABASE_URL")

    engine = create_async_engine(database_url)
    async with engine.begin() as connection:
        await connection.exec_driver_sql("CREATE EXTENSION IF NOT EXISTS vector")
        await connection.run_sync(Base.metadata.drop_all)
        await connection.run_sync(Base.metadata.create_all)

    factory = async_sessionmaker(engine, expire_on_commit=False)
    yield factory

    async with engine.begin() as connection:
        await connection.run_sync(Base.metadata.drop_all)
    await engine.dispose()


async def create_job(session_factory, *, status="queued", started_at=None):
    async with session_factory() as session:
        user = User(
            email=f"{uuid4()}@example.com",
            full_name="PostgreSQL Worker Test",
            password_hash="not-a-real-password-hash",
        )
        knowledge_base = KnowledgeBase(owner=user, name="Worker integration tests")
        document = Document(
            knowledge_base=knowledge_base,
            original_filename="guide.txt",
            storage_key=f"test/{uuid4()}.txt",
            content_type="text/plain",
            extension="txt",
            size_bytes=12,
            sha256="b" * 64,
            status="processing",
        )
        session.add(document)
        await session.flush()
        job = DocumentProcessingJob(
            document_id=document.id,
            status=status,
            started_at=started_at,
        )
        session.add(job)
        await session.commit()
        return job.id


@pytest.mark.asyncio
async def test_postgres_workers_claim_distinct_jobs(postgres_session_factory):
    first_id = await create_job(postgres_session_factory)
    second_id = await create_job(postgres_session_factory)

    claimed = await asyncio.gather(
        claim_next_job(postgres_session_factory),
        claim_next_job(postgres_session_factory),
    )

    assert set(claimed) == {first_id, second_id}

    async with postgres_session_factory() as session:
        jobs = (
            await session.scalars(
                select(DocumentProcessingJob).where(
                    DocumentProcessingJob.id.in_([first_id, second_id])
                )
            )
        ).all()
        assert all(job.status == "processing" for job in jobs)
        assert all(job.attempts == 1 for job in jobs)
        assert all(job.started_at is not None for job in jobs)


@pytest.mark.asyncio
async def test_postgres_worker_reclaims_stale_processing_job(postgres_session_factory):
    stale_started_at = datetime.now(UTC) - timedelta(minutes=11)
    job_id = await create_job(
        postgres_session_factory,
        status="processing",
        started_at=stale_started_at,
    )

    claimed_id = await claim_next_job(postgres_session_factory)

    assert claimed_id == job_id
    async with postgres_session_factory() as session:
        job = await session.get(DocumentProcessingJob, job_id)
        assert job is not None
        assert job.status == "processing"
        assert job.attempts == 1
        assert job.started_at > stale_started_at

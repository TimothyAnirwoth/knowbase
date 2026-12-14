import asyncio
import logging
from datetime import UTC, datetime, timedelta
from uuid import UUID

from sqlalchemy import and_, or_, select
from sqlalchemy.ext.asyncio import AsyncSession

from app.db.session import AsyncSessionFactory
from app.ingestion.extractors import ExtractionError
from app.ingestion.processing import process_document_content
from app.models.document import Document
from app.models.document_processing_job import DocumentProcessingJob
from app.storage.local import LocalStorage
from app.core.config import get_settings

logger = logging.getLogger(__name__)
MAX_ATTEMPTS = 3
POLL_INTERVAL_SECONDS = 2


async def run_job(job_id: UUID, session: AsyncSession) -> None:
    job = await session.get(DocumentProcessingJob, job_id)
    if job is None:
        return
    document = await session.get(Document, job.document_id)
    if document is None:
        job.status = "failed"
        job.error_message = "The source document no longer exists."
        job.finished_at = datetime.now(UTC)
        await session.commit()
        return
    try:
        await process_document_content(
            session, LocalStorage(get_settings().storage_local_path), document
        )
        job.status = "completed"
        job.error_message = None
        job.finished_at = datetime.now(UTC)
        await session.commit()
    except (OSError, ExtractionError, ValueError):
        await session.rollback()
        job = await session.get(DocumentProcessingJob, job_id)
        document = await session.get(Document, job.document_id) if job else None
        if job is None or document is None:
            return
        message = "Document processing failed. Check the file and try again."
        job.error_message = message
        if job.attempts < MAX_ATTEMPTS:
            job.status = "queued"
            document.status = "processing"
        else:
            job.status = "failed"
            job.finished_at = datetime.now(UTC)
            document.status = "failed"
            document.error_message = message
        await session.commit()
        logger.warning("Document processing job %s failed on attempt %s", job_id, job.attempts)


async def claim_next_job() -> UUID | None:
    async with AsyncSessionFactory() as session:
        async with session.begin():
            job = await session.scalar(
                select(DocumentProcessingJob)
                .where(
                    or_(
                        DocumentProcessingJob.status == "queued",
                        and_(
                            DocumentProcessingJob.status == "processing",
                            DocumentProcessingJob.started_at < datetime.now(UTC) - timedelta(minutes=10),
                        ),
                    )
                )
                .order_by(DocumentProcessingJob.created_at)
                .with_for_update(skip_locked=True)
                .limit(1)
            )
            if job is None:
                return None
            job.status = "processing"
            job.attempts += 1
            job.started_at = datetime.now(UTC)
            job.error_message = None
            return job.id


async def worker_loop() -> None:
    logger.info("Knowbase document worker started")
    while True:
        job_id = await claim_next_job()
        if job_id is None:
            await asyncio.sleep(POLL_INTERVAL_SECONDS)
            continue
        async with AsyncSessionFactory() as session:
            await run_job(job_id, session)


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO)
    asyncio.run(worker_loop())

from datetime import UTC, datetime
import uuid

from sqlalchemy import delete
from sqlalchemy.ext.asyncio import AsyncSession

from app.core.config import get_settings
from app.ingestion.chunking import chunk_text
from app.ingestion.extractors import ExtractionError, extract_text
from app.models.document import Document
from app.models.document_chunk import DocumentChunk
from app.storage.local import LocalStorage


async def process_document_content(
    session: AsyncSession, storage: LocalStorage, document: Document
) -> None:
    binary = await storage.read(document.storage_key)
    pages = extract_text(binary, document.extension)
    settings = get_settings()
    chunks: list[DocumentChunk] = []
    for page_number, page_text in pages:
        for content in chunk_text(
            page_text, settings.chunk_size_chars, settings.chunk_overlap_chars
        ):
            chunks.append(
                DocumentChunk(
                    document_id=document.id,
                    chunk_index=len(chunks),
                    content=content,
                    page_number=page_number,
                    character_count=len(content),
                )
            )
    if not chunks:
        raise ExtractionError("No extractable text was found in this document")
    await session.execute(delete(DocumentChunk).where(DocumentChunk.document_id == document.id))
    session.add_all(chunks)
    document.status = "ready"
    document.extracted_at = datetime.now(UTC)
    document.error_message = None
    await session.commit()

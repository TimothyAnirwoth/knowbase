import uuid
from datetime import UTC, datetime

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import func, select

from app.ai.embeddings import EmbeddingError, OpenAIEmbeddingClient
from app.api.dependencies import CurrentUser, EmbeddingsDep, SessionDep
from app.core.config import get_settings
from app.models.document import Document
from app.models.document_chunk import DocumentChunk
from app.models.knowledge_base import KnowledgeBase
from app.schemas.search import (
    EmbeddingProcessResponse,
    SearchResult,
    SemanticSearchRequest,
    SemanticSearchResponse,
)

router = APIRouter(tags=["semantic search"])
EMBEDDING_BATCH_SIZE = 64


async def get_owned_document(
    document_id: uuid.UUID, session: SessionDep, user: CurrentUser
) -> Document:
    document = await session.scalar(
        select(Document)
        .join(KnowledgeBase)
        .where(Document.id == document_id, KnowledgeBase.owner_id == user.id)
    )
    if document is None:
        raise HTTPException(status_code=404, detail="Document not found")
    return document


@router.post(
    "/documents/{document_id}/embed",
    response_model=EmbeddingProcessResponse,
)
async def embed_document(
    document_id: uuid.UUID,
    session: SessionDep,
    user: CurrentUser,
    embeddings: EmbeddingsDep,
) -> EmbeddingProcessResponse:
    document = await get_owned_document(document_id, session, user)
    if document.status != "ready":
        raise HTTPException(
            status_code=status.HTTP_409_CONFLICT,
            detail="Process the document before generating embeddings",
        )

    settings = get_settings()
    result = await session.scalars(
        select(DocumentChunk)
        .where(
            DocumentChunk.document_id == document.id,
            (
                DocumentChunk.embedding.is_(None)
                | (DocumentChunk.embedding_model != settings.embedding_model)
            ),
        )
        .order_by(DocumentChunk.chunk_index)
    )
    chunks = list(result.all())
    if not chunks:
        return EmbeddingProcessResponse(
            document_id=str(document.id),
            embedded_chunks=0,
            skipped_chunks=await session.scalar(
                select(func.count(DocumentChunk.id)).where(
                    DocumentChunk.document_id == document.id
                )
            )
            or 0,
            model=settings.embedding_model,
        )

    try:
        for offset in range(0, len(chunks), EMBEDDING_BATCH_SIZE):
            batch = chunks[offset : offset + EMBEDDING_BATCH_SIZE]
            vectors = await embeddings.embed([chunk.content for chunk in batch])
            for chunk, vector in zip(batch, vectors, strict=True):
                chunk.embedding = vector
                chunk.embedding_model = settings.embedding_model
                chunk.embedded_at = datetime.now(UTC)
        await session.commit()
    except EmbeddingError:
        await session.rollback()
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The embedding provider could not process this document",
        ) from None

    total = await session.scalar(
        select(func.count(DocumentChunk.id)).where(
            DocumentChunk.document_id == document.id
        )
    )
    return EmbeddingProcessResponse(
        document_id=str(document.id),
        embedded_chunks=len(chunks),
        skipped_chunks=max((total or 0) - len(chunks), 0),
        model=settings.embedding_model,
    )


@router.post(
    "/knowledge-bases/{knowledge_base_id}/search",
    response_model=SemanticSearchResponse,
)
async def semantic_search(
    knowledge_base_id: uuid.UUID,
    payload: SemanticSearchRequest,
    session: SessionDep,
    user: CurrentUser,
    embeddings: EmbeddingsDep,
) -> SemanticSearchResponse:
    knowledge_base = await session.scalar(
        select(KnowledgeBase.id).where(
            KnowledgeBase.id == knowledge_base_id,
            KnowledgeBase.owner_id == user.id,
        )
    )
    if knowledge_base is None:
        raise HTTPException(status_code=404, detail="Knowledge base not found")

    try:
        query_vector = (await embeddings.embed([payload.query]))[0]
    except (EmbeddingError, IndexError):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The embedding provider could not process the search query",
        ) from None

    distance = DocumentChunk.embedding.cosine_distance(query_vector).label("distance")
    rows = await session.execute(
        select(DocumentChunk, Document, distance)
        .join(Document, Document.id == DocumentChunk.document_id)
        .where(
            Document.knowledge_base_id == knowledge_base_id,
            DocumentChunk.embedding.is_not(None),
            DocumentChunk.embedding_model == get_settings().embedding_model,
        )
        .order_by(distance)
        .limit(payload.limit)
    )
    results = [
        SearchResult(
            chunk_id=str(chunk.id),
            document_id=str(document.id),
            document_name=document.original_filename,
            chunk_index=chunk.chunk_index,
            page_number=chunk.page_number,
            content=chunk.content,
            similarity=round(1 - float(distance_value), 4),
        )
        for chunk, document, distance_value in rows.all()
    ]
    return SemanticSearchResponse(query=payload.query, results=results)

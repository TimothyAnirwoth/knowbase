import uuid
from collections.abc import Sequence

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.ai.embeddings import EmbeddingError
from app.ai.llm import LLMError
from app.api.dependencies import CurrentUser, EmbeddingsDep, LLMDep, SessionDep
from app.core.config import get_settings
from app.models.document import Document
from app.models.document_chunk import DocumentChunk
from app.models.knowledge_base import KnowledgeBase
from app.schemas.answers import AnswerSource, AskRequest, AskResponse

router = APIRouter(tags=["question answering"])


@router.post(
    "/knowledge-bases/{knowledge_base_id}/ask",
    response_model=AskResponse,
)
async def ask_knowledge_base(
    knowledge_base_id: uuid.UUID,
    payload: AskRequest,
    session: SessionDep,
    user: CurrentUser,
    embeddings: EmbeddingsDep,
    llm: LLMDep,
) -> AskResponse:
    return await _answer_question(
        knowledge_base_id, payload, session, user, embeddings, llm
    )


async def _answer_question(
    knowledge_base_id: uuid.UUID,
    payload: AskRequest,
    session: SessionDep,
    user: CurrentUser,
    embeddings: EmbeddingsDep,
    llm: LLMDep,
    history: Sequence[dict[str, str]] = (),
) -> AskResponse:
    owned_id = await session.scalar(
        select(KnowledgeBase.id).where(
            KnowledgeBase.id == knowledge_base_id,
            KnowledgeBase.owner_id == user.id,
        )
    )
    if owned_id is None:
        raise HTTPException(status_code=404, detail="Knowledge base not found")

    bounded_history = list(history[-8:])
    retrieval_context = "\n".join(
        f"{item['role']}: {item['content'][:500]}" for item in bounded_history
    )
    retrieval_query = (
        f"Conversation context:\n{retrieval_context}\n\n"
        f"Current question:\n{payload.question}"
        if retrieval_context
        else payload.question
    )
    try:
        query_vector = (await embeddings.embed([retrieval_query]))[0]
    except (EmbeddingError, IndexError):
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The embedding provider could not process the question",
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
    retrieved = rows.all()
    if not retrieved:
        return AskResponse(
            question=payload.question,
            answer="I could not find relevant information in this knowledge base.",
            sources=[],
            insufficient_evidence=True,
        )

    context = []
    source_lookup = {}
    for index, (chunk, document, _) in enumerate(retrieved, start=1):
        source_id = f"S{index}"
        context.append(
            {
                "source_id": source_id,
                "document_name": document.original_filename,
                "chunk_index": str(chunk.chunk_index),
                "content": chunk.content,
            }
        )
        source_lookup[source_id] = AnswerSource(
            source_id=source_id,
            document_id=str(document.id),
            document_name=document.original_filename,
            chunk_id=str(chunk.id),
            chunk_index=chunk.chunk_index,
            page_number=chunk.page_number,
            excerpt=chunk.content[:500],
        )

    try:
        generated = await llm.answer(payload.question, context, history=bounded_history)
    except LLMError:
        raise HTTPException(
            status_code=status.HTTP_502_BAD_GATEWAY,
            detail="The answer generation provider could not complete the request",
        ) from None

    answer = generated["answer"].strip()
    cited_ids = list(dict.fromkeys(generated["sources"]))
    sources = [source_lookup[source_id] for source_id in cited_ids if source_id in source_lookup]
    insufficient = not answer or not sources
    if not answer:
        answer = "I could not find enough evidence in this knowledge base to answer."
    if insufficient and sources:
        sources = []

    return AskResponse(
        question=payload.question,
        answer=answer,
        sources=sources,
        insufficient_evidence=insufficient,
    )

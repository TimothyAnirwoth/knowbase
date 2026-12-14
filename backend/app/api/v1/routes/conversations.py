import uuid

from fastapi import APIRouter, HTTPException, status
from sqlalchemy import select

from app.api.dependencies import CurrentUser, EmbeddingsDep, LLMDep, SessionDep
from app.api.v1.routes.ask import ask_knowledge_base
from app.models.conversation import Conversation, Message
from app.models.knowledge_base import KnowledgeBase
from app.schemas.answers import AskRequest
from app.schemas.conversations import (
    ConversationCreate,
    ConversationMessageCreate,
    ConversationMessageResponse,
    ConversationRead,
    MessageRead,
)

router = APIRouter(tags=["conversations"])
MAX_CONTEXT_MESSAGES = 8


async def get_owned_conversation(
    session: SessionDep,
    conversation_id: uuid.UUID,
    user_id: uuid.UUID,
) -> Conversation:
    conversation = await session.scalar(
        select(Conversation).where(
            Conversation.id == conversation_id,
            Conversation.user_id == user_id,
        )
    )
    if conversation is None:
        raise HTTPException(status_code=404, detail="Conversation not found")
    return conversation


@router.post(
    "/knowledge-bases/{knowledge_base_id}/conversations",
    response_model=ConversationRead,
    status_code=status.HTTP_201_CREATED,
)
async def create_conversation(
    knowledge_base_id: uuid.UUID,
    payload: ConversationCreate,
    session: SessionDep,
    user: CurrentUser,
) -> Conversation:
    knowledge_base = await session.scalar(
        select(KnowledgeBase).where(
            KnowledgeBase.id == knowledge_base_id,
            KnowledgeBase.owner_id == user.id,
        )
    )
    if knowledge_base is None:
        raise HTTPException(status_code=404, detail="Knowledge base not found")
    conversation = Conversation(
        knowledge_base_id=knowledge_base_id,
        user_id=user.id,
        title=(payload.title or "New conversation").strip(),
    )
    session.add(conversation)
    await session.commit()
    await session.refresh(conversation)
    return conversation


@router.get(
    "/knowledge-bases/{knowledge_base_id}/conversations",
    response_model=list[ConversationRead],
)
async def list_conversations(
    knowledge_base_id: uuid.UUID,
    session: SessionDep,
    user: CurrentUser,
) -> list[Conversation]:
    owned = await session.scalar(
        select(KnowledgeBase.id).where(
            KnowledgeBase.id == knowledge_base_id,
            KnowledgeBase.owner_id == user.id,
        )
    )
    if owned is None:
        raise HTTPException(status_code=404, detail="Knowledge base not found")
    result = await session.scalars(
        select(Conversation)
        .where(
            Conversation.knowledge_base_id == knowledge_base_id,
            Conversation.user_id == user.id,
        )
        .order_by(Conversation.updated_at.desc())
    )
    return list(result.all())


@router.get(
    "/conversations/{conversation_id}/messages",
    response_model=list[MessageRead],
)
async def list_messages(
    conversation_id: uuid.UUID,
    session: SessionDep,
    user: CurrentUser,
) -> list[Message]:
    conversation = await get_owned_conversation(session, conversation_id, user.id)
    result = await session.scalars(
        select(Message)
        .where(Message.conversation_id == conversation.id)
        .order_by(Message.created_at, Message.id)
    )
    return list(result.all())


@router.post(
    "/conversations/{conversation_id}/messages",
    response_model=ConversationMessageResponse,
)
async def send_message(
    conversation_id: uuid.UUID,
    payload: ConversationMessageCreate,
    session: SessionDep,
    user: CurrentUser,
    embeddings: EmbeddingsDep,
    llm: LLMDep,
) -> ConversationMessageResponse:
    conversation = await get_owned_conversation(session, conversation_id, user.id)
    previous = await session.scalars(
        select(Message)
        .where(Message.conversation_id == conversation.id)
        .order_by(Message.created_at.desc(), Message.id.desc())
        .limit(MAX_CONTEXT_MESSAGES)
    )
    history = [
        {"role": message.role, "content": message.content}
        for message in reversed(previous.all())
    ]
    answer = await ask_knowledge_base(
        conversation.knowledge_base_id,
        AskRequest(question=payload.question, limit=payload.limit),
        session,
        user,
        embeddings,
        llm,
        history=history,
    )
    user_message = Message(
        conversation_id=conversation.id,
        role="user",
        content=payload.question,
    )
    assistant_message = Message(
        conversation_id=conversation.id,
        role="assistant",
        content=answer.answer,
        sources=[source.model_dump(mode="json") for source in answer.sources],
    )
    if conversation.title == "New conversation":
        conversation.title = payload.question.strip()[:157]
        if len(payload.question.strip()) > 157:
            conversation.title += "..."
    session.add_all([user_message, assistant_message])
    await session.commit()
    await session.refresh(user_message)
    await session.refresh(assistant_message)
    await session.refresh(conversation)
    return ConversationMessageResponse(
        user_message=user_message,
        assistant_message=assistant_message,
        insufficient_evidence=answer.insufficient_evidence,
    )


@router.delete("/conversations/{conversation_id}", status_code=status.HTTP_204_NO_CONTENT)
async def delete_conversation(
    conversation_id: uuid.UUID,
    session: SessionDep,
    user: CurrentUser,
) -> None:
    conversation = await get_owned_conversation(session, conversation_id, user.id)
    await session.delete(conversation)
    await session.commit()

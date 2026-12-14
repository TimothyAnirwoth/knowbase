import uuid
from datetime import datetime

from pydantic import BaseModel, Field


class ConversationCreate(BaseModel):
    title: str | None = Field(default=None, min_length=1, max_length=160)


class ConversationRead(BaseModel):
    id: uuid.UUID
    knowledge_base_id: uuid.UUID
    title: str
    created_at: datetime
    updated_at: datetime

    model_config = {"from_attributes": True}


class MessageRead(BaseModel):
    id: uuid.UUID
    role: str
    content: str
    sources: list[dict] | None
    created_at: datetime

    model_config = {"from_attributes": True}


class ConversationMessageCreate(BaseModel):
    question: str = Field(min_length=2, max_length=4000)
    limit: int = Field(default=5, ge=1, le=10)


class ConversationMessageResponse(BaseModel):
    user_message: MessageRead
    assistant_message: MessageRead
    insufficient_evidence: bool

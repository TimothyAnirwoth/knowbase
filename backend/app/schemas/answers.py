from pydantic import BaseModel, Field


class AskRequest(BaseModel):
    question: str = Field(min_length=2, max_length=4000)
    limit: int = Field(default=5, ge=1, le=10)


class AnswerSource(BaseModel):
    source_id: str
    document_id: str
    document_name: str
    chunk_id: str
    chunk_index: int
    page_number: int | None
    excerpt: str


class AskResponse(BaseModel):
    question: str
    answer: str
    sources: list[AnswerSource]
    insufficient_evidence: bool

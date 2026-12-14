from pydantic import BaseModel, Field


class SemanticSearchRequest(BaseModel):
    query: str = Field(min_length=2, max_length=2000)
    limit: int = Field(default=5, ge=1, le=20)


class SearchResult(BaseModel):
    chunk_id: str
    document_id: str
    document_name: str
    chunk_index: int
    page_number: int | None
    content: str
    similarity: float


class SemanticSearchResponse(BaseModel):
    query: str
    results: list[SearchResult]


class EmbeddingProcessResponse(BaseModel):
    document_id: str
    embedded_chunks: int
    skipped_chunks: int
    model: str

from collections.abc import Sequence

import httpx

from app.core.config import get_settings


class EmbeddingError(RuntimeError):
    """Raised when the configured embedding provider cannot create vectors."""


class OpenAIEmbeddingClient:
    def __init__(self, api_key: str, model: str, dimensions: int = 1536) -> None:
        self.api_key = api_key
        self.model = model
        self.dimensions = dimensions

    async def embed(self, texts: Sequence[str]) -> list[list[float]]:
        if not texts:
            return []
        payload = {
            "model": self.model,
            "input": list(texts),
            "dimensions": self.dimensions,
            "encoding_format": "float",
        }
        headers = {"Authorization": f"Bearer {self.api_key}"}
        try:
            async with httpx.AsyncClient(timeout=45.0) as client:
                response = await client.post(
                    "https://api.openai.com/v1/embeddings",
                    json=payload,
                    headers=headers,
                )
                response.raise_for_status()
                body = response.json()
        except (httpx.HTTPError, ValueError) as exc:
            raise EmbeddingError("The embedding provider request failed") from exc

        try:
            items = sorted(body["data"], key=lambda item: item["index"])
            vectors = [item["embedding"] for item in items]
            if len(vectors) != len(texts):
                raise ValueError("Embedding response count mismatch")
            for vector in vectors:
                if len(vector) != self.dimensions or not all(
                    isinstance(value, (int, float)) for value in vector
                ):
                    raise ValueError("Embedding dimensions or values are invalid")
            return [[float(value) for value in vector] for vector in vectors]
        except (KeyError, TypeError, ValueError) as exc:
            raise EmbeddingError("The embedding provider returned an invalid response") from exc


def get_embedding_client() -> OpenAIEmbeddingClient:
    settings = get_settings()
    if not settings.embedding_api_key:
        raise EmbeddingError("Embedding provider is not configured")
    return OpenAIEmbeddingClient(
        api_key=settings.embedding_api_key,
        model=settings.embedding_model,
        dimensions=1536,
    )

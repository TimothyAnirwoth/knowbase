import pytest

from app.ai.embeddings import EmbeddingError, OpenAIEmbeddingClient


class MockResponse:
    def __init__(self, body):
        self.body = body

    def raise_for_status(self):
        return None

    def json(self):
        return self.body


class MockAsyncClient:
    response_body = {"data": []}
    request_payload = None

    def __init__(self, timeout):
        self.timeout = timeout

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        return None

    async def post(self, url, json, headers):
        self.request_payload = json
        type(self).request_payload = json
        return MockResponse(type(self).response_body)


@pytest.mark.asyncio
async def test_embedding_client_sorts_results_by_input_index(monkeypatch):
    MockAsyncClient.response_body = {
        "data": [
            {"index": 1, "embedding": [0.4, 0.5, 0.6]},
            {"index": 0, "embedding": [0.1, 0.2, 0.3]},
        ]
    }
    monkeypatch.setattr("app.ai.embeddings.httpx.AsyncClient", MockAsyncClient)
    client = OpenAIEmbeddingClient(api_key="test-key", model="test-model", dimensions=3)

    vectors = await client.embed(["first text", "second text"])

    assert vectors == [[0.1, 0.2, 0.3], [0.4, 0.5, 0.6]]
    assert MockAsyncClient.request_payload["input"] == ["first text", "second text"]
    assert MockAsyncClient.request_payload["dimensions"] == 3


@pytest.mark.asyncio
async def test_embedding_client_rejects_wrong_dimensions(monkeypatch):
    MockAsyncClient.response_body = {
        "data": [{"index": 0, "embedding": [0.1, 0.2]}]
    }
    monkeypatch.setattr("app.ai.embeddings.httpx.AsyncClient", MockAsyncClient)
    client = OpenAIEmbeddingClient(api_key="test-key", model="test-model", dimensions=3)

    with pytest.raises(EmbeddingError, match="invalid response"):
        await client.embed(["text"])


@pytest.mark.asyncio
async def test_embedding_client_handles_empty_input_without_request():
    client = OpenAIEmbeddingClient(api_key="test-key", model="test-model", dimensions=3)

    assert await client.embed([]) == []

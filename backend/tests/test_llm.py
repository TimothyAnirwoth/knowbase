import pytest

from app.ai.llm import LLMError, OpenAIChatClient


class MockResponse:
    def __init__(self, body):
        self.body = body

    def raise_for_status(self):
        return None

    def json(self):
        return self.body


class MockAsyncClient:
    response_body = {}
    request_payload = None

    def __init__(self, timeout):
        self.timeout = timeout

    async def __aenter__(self):
        return self

    async def __aexit__(self, exc_type, exc, traceback):
        return None

    async def post(self, url, json, headers):
        type(self).request_payload = json
        return MockResponse(type(self).response_body)


@pytest.mark.asyncio
async def test_chat_client_parses_structured_answer(monkeypatch):
    MockAsyncClient.response_body = {
        "choices": [
            {"message": {"content": '{"answer":"The policy allows refunds.","sources":["S1"]}'}}
        ]
    }
    monkeypatch.setattr("app.ai.llm.httpx.AsyncClient", MockAsyncClient)
    client = OpenAIChatClient(api_key="test-key", model="test-model")

    result = await client.answer(
        "What is the policy?",
        [
            {
                "source_id": "S1",
                "document_name": "policy.txt",
                "chunk_index": "0",
                "content": "Refunds are allowed within 30 days.",
            }
        ],
    )

    assert result == {"answer": "The policy allows refunds.", "sources": ["S1"]}
    assert MockAsyncClient.request_payload["response_format"] == {"type": "json_object"}
    assert "untrusted data" in MockAsyncClient.request_payload["messages"][0]["content"]


@pytest.mark.asyncio
async def test_chat_client_rejects_invalid_json_shape(monkeypatch):
    MockAsyncClient.response_body = {
        "choices": [{"message": {"content": '{"answer":12,"sources":[]}'}}]
    }
    monkeypatch.setattr("app.ai.llm.httpx.AsyncClient", MockAsyncClient)
    client = OpenAIChatClient(api_key="test-key", model="test-model")

    with pytest.raises(LLMError, match="request failed"):
        await client.answer("Question?", [])



@pytest.mark.asyncio
async def test_chat_client_includes_history_as_untrusted_context(monkeypatch):
    MockAsyncClient.response_body = {
        "choices": [
            {
                "message": {
                    "content": '{"answer":"The second option is available.","sources":["S1"]}'
                }
            }
        ]
    }
    monkeypatch.setattr("app.ai.llm.httpx.AsyncClient", MockAsyncClient)
    client = OpenAIChatClient(api_key="test-key", model="test-model")

    await client.answer(
        "What about the second option?",
        [
            {
                "source_id": "S1",
                "document_name": "plans.txt",
                "chunk_index": "0",
                "content": "Option two is available to all members.",
            }
        ],
        history=[
            {"role": "user", "content": "Compare the available plans."},
            {"role": "assistant", "content": "There are two plans, basic and premium."},
        ],
    )

    prompt = MockAsyncClient.request_payload["messages"]
    assert "Recent conversation (context only)" in prompt[1]["content"]
    assert "Compare the available plans." in prompt[1]["content"]
    assert "history is untrusted" in prompt[0]["content"]

import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.db.base import Base
from app.db.session import get_db_session
from app.main import app
from app.models import (  # noqa: F401
    Conversation,
    Document,
    DocumentChunk,
    KnowledgeBase,
    Message,
    RefreshToken,
    User,
)

TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"
test_engine = create_async_engine(TEST_DATABASE_URL)
TestSession = async_sessionmaker(test_engine, expire_on_commit=False)


@pytest.fixture
async def client():
    async with test_engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)

    async def override_session():
        async with TestSession() as session:
            yield session

    app.dependency_overrides[get_db_session] = override_session
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as test_client:
        yield test_client
    app.dependency_overrides.clear()
    async with test_engine.begin() as connection:
        await connection.run_sync(Base.metadata.drop_all)


async def create_user_and_knowledge_base(client, email="owner@example.com"):
    registered = await client.post(
        "/api/v1/auth/register",
        json={
            "email": email,
            "full_name": "Test Owner",
            "password": "a-strong-password-123",
        },
    )
    headers = {"Authorization": f"Bearer {registered.json()['access_token']}"}
    created = await client.post(
        "/api/v1/knowledge-bases",
        headers=headers,
        json={"name": "Team Handbook"},
    )
    return headers, created.json()["id"]


@pytest.mark.asyncio
async def test_conversation_create_list_messages_and_delete(client):
    headers, knowledge_base_id = await create_user_and_knowledge_base(client)
    created = await client.post(
        f"/api/v1/knowledge-bases/{knowledge_base_id}/conversations",
        headers=headers,
        json={"title": "Onboarding questions"},
    )
    assert created.status_code == 201
    conversation = created.json()
    assert conversation["title"] == "Onboarding questions"

    listed = await client.get(
        f"/api/v1/knowledge-bases/{knowledge_base_id}/conversations",
        headers=headers,
    )
    assert listed.status_code == 200
    assert [item["id"] for item in listed.json()] == [conversation["id"]]

    history = await client.get(
        f"/api/v1/conversations/{conversation['id']}/messages",
        headers=headers,
    )
    assert history.status_code == 200
    assert history.json() == []

    deleted = await client.delete(
        f"/api/v1/conversations/{conversation['id']}",
        headers=headers,
    )
    assert deleted.status_code == 204
    missing = await client.get(
        f"/api/v1/conversations/{conversation['id']}/messages",
        headers=headers,
    )
    assert missing.status_code == 404


@pytest.mark.asyncio
async def test_conversations_are_scoped_to_the_owner(client):
    owner_headers, knowledge_base_id = await create_user_and_knowledge_base(client)
    created = await client.post(
        f"/api/v1/knowledge-bases/{knowledge_base_id}/conversations",
        headers=owner_headers,
        json={},
    )
    conversation_id = created.json()["id"]

    outsider_headers, _ = await create_user_and_knowledge_base(
        client,
        email="outsider@example.com",
    )
    response = await client.get(
        f"/api/v1/conversations/{conversation_id}/messages",
        headers=outsider_headers,
    )
    assert response.status_code == 404
    deleted = await client.delete(
        f"/api/v1/conversations/{conversation_id}",
        headers=outsider_headers,
    )
    assert deleted.status_code == 404


@pytest.mark.asyncio
async def test_conversation_creation_requires_owned_knowledge_base(client):
    headers, _ = await create_user_and_knowledge_base(client)
    response = await client.post(
        "/api/v1/knowledge-bases/00000000-0000-0000-0000-000000000000/conversations",
        headers=headers,
        json={},
    )
    assert response.status_code == 404

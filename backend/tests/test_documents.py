import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.api.dependencies import get_storage
from app.db.base import Base
from app.db.session import get_db_session
from app.main import app
from app.models import Document, KnowledgeBase, RefreshToken, User  # noqa: F401
from app.storage.local import LocalStorage

TEST_DATABASE_URL = "sqlite+aiosqlite:///:memory:"
test_engine = create_async_engine(TEST_DATABASE_URL)
TestSession = async_sessionmaker(test_engine, expire_on_commit=False)


@pytest.fixture
async def client(tmp_path):
    async with test_engine.begin() as connection:
        await connection.run_sync(Base.metadata.create_all)

    async def override_session():
        async with TestSession() as session:
            yield session

    app.dependency_overrides[get_db_session] = override_session
    app.dependency_overrides[get_storage] = lambda: LocalStorage(str(tmp_path))
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as test_client:
        yield test_client
    app.dependency_overrides.clear()
    async with test_engine.begin() as connection:
        await connection.run_sync(Base.metadata.drop_all)


async def create_account_and_knowledge_base(client):
    registered = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "owner@example.com",
            "full_name": "Owner User",
            "password": "a-strong-password-123",
        },
    )
    access_token = registered.json()["access_token"]
    headers = {"Authorization": f"Bearer {access_token}"}
    created = await client.post(
        "/api/v1/knowledge-bases",
        headers=headers,
        json={"name": "Product Handbook", "description": "Internal reference material"},
    )
    assert created.status_code == 201
    return headers, created.json()["id"]


@pytest.mark.asyncio
async def test_create_upload_list_get_and_delete_document(client, tmp_path):
    headers, knowledge_base_id = await create_account_and_knowledge_base(client)

    uploaded = await client.post(
        f"/api/v1/knowledge-bases/{knowledge_base_id}/documents",
        headers=headers,
        files={"file": ("getting-started.txt", b"Knowbase stores knowledge.", "text/plain")},
    )
    assert uploaded.status_code == 201
    document = uploaded.json()
    assert document["original_filename"] == "getting-started.txt"
    assert document["size_bytes"] == len(b"Knowbase stores knowledge.")
    assert document["status"] == "uploaded"

    stored_file = tmp_path / document["id"]  # storage key is owner UUID / document UUID
    assert list(tmp_path.rglob("*.txt"))

    listed = await client.get(
        f"/api/v1/knowledge-bases/{knowledge_base_id}/documents", headers=headers
    )
    assert listed.status_code == 200
    assert len(listed.json()) == 1

    fetched = await client.get(f"/api/v1/documents/{document['id']}", headers=headers)
    assert fetched.status_code == 200

    deleted = await client.delete(f"/api/v1/documents/{document['id']}", headers=headers)
    assert deleted.status_code == 204
    assert not list(tmp_path.rglob("*.txt"))


@pytest.mark.asyncio
async def test_upload_rejects_invalid_file_content(client):
    headers, knowledge_base_id = await create_account_and_knowledge_base(client)
    response = await client.post(
        f"/api/v1/knowledge-bases/{knowledge_base_id}/documents",
        headers=headers,
        files={"file": ("fake.pdf", b"not a PDF", "application/pdf")},
    )
    assert response.status_code == 400


@pytest.mark.asyncio
async def test_documents_are_scoped_to_the_owner(client):
    headers, knowledge_base_id = await create_account_and_knowledge_base(client)
    outsider = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "outsider@example.com",
            "full_name": "Outsider",
            "password": "another-strong-password-123",
        },
    )
    outsider_headers = {
        "Authorization": f"Bearer {outsider.json()['access_token']}"
    }
    response = await client.get(
        f"/api/v1/knowledge-bases/{knowledge_base_id}/documents",
        headers=outsider_headers,
    )
    assert response.status_code == 404
    assert (await client.get("/api/v1/knowledge-bases", headers=outsider_headers)).json() == []

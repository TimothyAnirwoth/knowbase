import pytest
from httpx import ASGITransport, AsyncClient
from sqlalchemy import select
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.api.dependencies import get_storage
from app.db.base import Base
from app.db.session import get_db_session
from app.ingestion.chunking import chunk_text
from app.main import app
from app.models import (
    Document,
    DocumentChunk,
    DocumentProcessingJob,
    KnowledgeBase,
    RefreshToken,
    User,
)  # noqa: F401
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
    headers = {"Authorization": f"Bearer {registered.json()['access_token']}"}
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
    assert document["status"] == "uploaded"
    assert list(tmp_path.rglob("*.txt"))
    listed = await client.get(
        f"/api/v1/knowledge-bases/{knowledge_base_id}/documents", headers=headers
    )
    assert listed.status_code == 200 and len(listed.json()) == 1
    fetched = await client.get(f"/api/v1/documents/{document['id']}", headers=headers)
    assert fetched.status_code == 200
    deleted = await client.delete(f"/api/v1/documents/{document['id']}", headers=headers)
    assert deleted.status_code == 204
    assert not list(tmp_path.rglob("*.txt"))


@pytest.mark.asyncio
async def test_process_document_queues_durable_job_and_is_idempotent(client):
    headers, knowledge_base_id = await create_account_and_knowledge_base(client)
    uploaded = await client.post(
        f"/api/v1/knowledge-bases/{knowledge_base_id}/documents",
        headers=headers,
        files={
            "file": (
                "guide.txt",
                b"Knowbase extracts useful information into searchable chunks.",
                "text/plain",
            )
        },
    )
    document_id = uploaded.json()["id"]
    queued = await client.post(f"/api/v1/documents/{document_id}/process", headers=headers)
    assert queued.status_code == 202
    assert queued.json()["status"] == "processing"

    again = await client.post(f"/api/v1/documents/{document_id}/process", headers=headers)
    assert again.status_code == 202
    assert again.json()["status"] == "processing"

    async with TestSession() as session:
        jobs = await session.scalars(
            select(DocumentProcessingJob).where(
                DocumentProcessingJob.document_id == document_id
            )
        )
        assert len(list(jobs.all())) == 1
        chunks = await session.scalars(
            select(DocumentChunk).where(DocumentChunk.document_id == document_id)
        )
        assert list(chunks.all()) == []


@pytest.mark.asyncio
async def test_invalid_document_is_queued_for_worker_failure_handling(client):
    headers, knowledge_base_id = await create_account_and_knowledge_base(client)
    uploaded = await client.post(
        f"/api/v1/knowledge-bases/{knowledge_base_id}/documents",
        headers=headers,
        files={"file": ("broken.pdf", b"%PDF-not-a-valid-document", "application/pdf")},
    )
    document_id = uploaded.json()["id"]
    response = await client.post(f"/api/v1/documents/{document_id}/process", headers=headers)
    assert response.status_code == 202
    assert response.json()["status"] == "processing"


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
    _, knowledge_base_id = await create_account_and_knowledge_base(client)
    outsider = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "outsider@example.com",
            "full_name": "Outsider",
            "password": "another-strong-password-123",
        },
    )
    headers = {"Authorization": f"Bearer {outsider.json()['access_token']}"}
    response = await client.get(
        f"/api/v1/knowledge-bases/{knowledge_base_id}/documents", headers=headers
    )
    assert response.status_code == 404
    assert (await client.get("/api/v1/knowledge-bases", headers=headers)).json() == []


def test_chunking_respects_overlap_and_empty_text():
    chunks = chunk_text("one two three four five six seven", size=15, overlap=4)
    assert len(chunks) > 1
    assert chunks[0][-3:] in chunks[1]
    assert chunk_text("  ", size=200, overlap=10) == []

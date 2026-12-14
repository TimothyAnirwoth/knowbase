import pytest
from fastapi.testclient import TestClient
from sqlalchemy.ext.asyncio import async_sessionmaker, create_async_engine

from app.db.base import Base
from app.db.session import get_db_session
from app.main import app
from app.models import RefreshToken, User  # noqa: F401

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
    with TestClient(app) as test_client:
        yield test_client
    app.dependency_overrides.clear()
    async with test_engine.begin() as connection:
        await connection.run_sync(Base.metadata.drop_all)


@pytest.mark.asyncio
async def test_registration_login_me_refresh_and_logout(client):
    response = client.post(
        "/api/v1/auth/register",
        json={
            "email": "  USER@example.com ",
            "full_name": "Test User",
            "password": "a-strong-password-123",
        },
    )
    assert response.status_code == 201
    tokens = response.json()
    assert tokens["token_type"] == "bearer"

    me = client.get(
        "/api/v1/auth/me",
        headers={"Authorization": f"Bearer {tokens['access_token']}"},
    )
    assert me.status_code == 200
    assert me.json()["email"] == "user@example.com"

    rotated = client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert rotated.status_code == 200
    next_tokens = rotated.json()
    assert next_tokens["refresh_token"] != tokens["refresh_token"]

    replay = client.post("/api/v1/auth/refresh", json={"refresh_token": tokens["refresh_token"]})
    assert replay.status_code == 401

    logout = client.post("/api/v1/auth/logout", json={"refresh_token": next_tokens["refresh_token"]})
    assert logout.status_code == 204

    after_logout = client.post(
        "/api/v1/auth/refresh", json={"refresh_token": next_tokens["refresh_token"]}
    )
    assert after_logout.status_code == 401


@pytest.mark.asyncio
async def test_duplicate_email_is_rejected(client):
    payload = {
        "email": "same@example.com",
        "full_name": "Same User",
        "password": "a-strong-password-123",
    }
    assert client.post("/api/v1/auth/register", json=payload).status_code == 201
    assert client.post("/api/v1/auth/register", json=payload).status_code == 409


def test_me_requires_authentication():
    response = TestClient(app).get("/api/v1/auth/me")
    assert response.status_code == 401

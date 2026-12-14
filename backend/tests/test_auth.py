import pytest
from httpx import ASGITransport, AsyncClient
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
    async with AsyncClient(transport=ASGITransport(app=app), base_url="http://test") as test_client:
        yield test_client
    app.dependency_overrides.clear()
    async with test_engine.begin() as connection:
        await connection.run_sync(Base.metadata.drop_all)


async def csrf_headers(client: AsyncClient) -> dict[str, str]:
    response = await client.get("/api/v1/auth/csrf")
    assert response.status_code == 200
    return {"X-CSRF-Token": response.json()["csrf_token"]}


@pytest.mark.asyncio
async def test_cookie_registration_login_me_refresh_and_logout(client):
    headers = await csrf_headers(client)
    payload = {
        "email": "user@example.com",
        "full_name": "Test User",
        "password": "a-strong-password-123",
    }
    response = await client.post("/api/v1/auth/register", json=payload, headers=headers)
    assert response.status_code == 201
    assert response.json() == {"authenticated": True}
    assert "knowbase_access" in client.cookies
    assert "knowbase_refresh" in client.cookies
    assert "HttpOnly" in response.headers.get("set-cookie", "")

    me = await client.get("/api/v1/auth/me")
    assert me.status_code == 200
    assert me.json()["email"] == "user@example.com"

    login = await client.post(
        "/api/v1/auth/login",
        json={"email": "USER@example.com", "password": payload["password"]},
        headers=headers,
    )
    assert login.status_code == 200

    bad_login = await client.post(
        "/api/v1/auth/login",
        json={"email": payload["email"], "password": "incorrect-password"},
        headers=headers,
    )
    assert bad_login.status_code == 401

    old_refresh = client.cookies.get("knowbase_refresh")
    rotated = await client.post("/api/v1/auth/refresh", headers=headers)
    assert rotated.status_code == 200
    assert client.cookies.get("knowbase_refresh") != old_refresh

    logout = await client.post("/api/v1/auth/logout", headers=headers)
    assert logout.status_code == 204
    assert (await client.post("/api/v1/auth/refresh", headers=headers)).status_code == 401


@pytest.mark.asyncio
async def test_refresh_token_reuse_revokes_family(client):
    headers = await csrf_headers(client)
    payload = {
        "email": "reuse@example.com",
        "full_name": "Reuse Test",
        "password": "a-strong-password-123",
    }
    registration = await client.post(
        "/api/v1/auth/register",
        json=payload,
        headers=headers,
    )
    assert registration.status_code == 201
    old_refresh = client.cookies.get("knowbase_refresh")
    assert (await client.post("/api/v1/auth/refresh", headers=headers)).status_code == 200
    client.cookies.set("knowbase_refresh", old_refresh)
    replay = await client.post("/api/v1/auth/refresh", headers=headers)
    assert replay.status_code == 401


@pytest.mark.asyncio
async def test_state_changing_requests_require_csrf(client):
    response = await client.post(
        "/api/v1/auth/register",
        json={
            "email": "csrf@example.com",
            "full_name": "CSRF User",
            "password": "a-strong-password-123",
        },
    )
    assert response.status_code == 403


@pytest.mark.asyncio
async def test_duplicate_email_is_rejected(client):
    headers = await csrf_headers(client)
    payload = {
        "email": "same@example.com",
        "full_name": "Same User",
        "password": "a-strong-password-123",
    }
    registration = await client.post(
        "/api/v1/auth/register",
        json=payload,
        headers=headers,
    )
    assert registration.status_code == 201
    duplicate = await client.post(
        "/api/v1/auth/register",
        json=payload,
        headers=headers,
    )
    assert duplicate.status_code == 409


@pytest.mark.asyncio
async def test_me_requires_authentication(client):
    response = await client.get("/api/v1/auth/me")
    assert response.status_code == 401

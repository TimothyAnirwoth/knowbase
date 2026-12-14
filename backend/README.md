# Knowbase backend

FastAPI service for authentication, authorization, document ingestion, retrieval, and AI orchestration.

## Requirements
- Python 3.12+
- PostgreSQL 16 with pgvector (root Docker Compose setup)

## Local setup
From the repository root:

```bash
cp .env.example .env
docker compose up -d db
cd backend
python -m venv .venv
# Activate the virtual environment, then:
pip install -e ".[dev]"
alembic upgrade head
uvicorn app.main:app --reload
```

API: http://localhost:8000. OpenAPI docs: /docs.

## Authentication endpoints
- POST /api/v1/auth/register — create an account and receive tokens.
- POST /api/v1/auth/login — verify credentials and receive tokens.
- POST /api/v1/auth/refresh — rotate a refresh token.
- POST /api/v1/auth/logout — revoke a refresh token.
- GET /api/v1/auth/me — return the authenticated account (Bearer access token).

Access tokens expire after 15 minutes by default. Refresh tokens are opaque random values; only SHA-256 hashes are stored in the database. Reuse of a revoked token revokes the remaining tokens in its family.

## Checks
Run from backend/:

```bash
pytest
ruff check .
ruff format --check .
```

## Migrations
```bash
alembic upgrade head
alembic revision --autogenerate -m "describe schema change"
```

Import new SQLAlchemy model modules in Alembic's env.py before generating migrations.

## Health endpoints
- GET /health and /api/v1/health: process liveness.
- GET /health/ready and /api/v1/health/ready: database readiness.

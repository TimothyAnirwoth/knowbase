# Knowbase backend

FastAPI service for authentication, knowledge-base management, private document storage, ingestion, retrieval, and AI orchestration.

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

## Knowledge-base endpoints
- POST /api/v1/knowledge-bases — create a knowledge base.
- GET /api/v1/knowledge-bases — list the current user's knowledge bases.
- GET /api/v1/knowledge-bases/{id} — read an owned knowledge base.

## Document endpoints
- POST /api/v1/knowledge-bases/{id}/documents — upload a PDF, DOCX, TXT, or Markdown file.
- GET /api/v1/knowledge-bases/{id}/documents — list documents in an owned knowledge base.
- GET /api/v1/documents/{id} — read document metadata.
- DELETE /api/v1/documents/{id} — delete the document and its stored binary.

Uploads are limited to 20 MiB by default. File extension, declared media type, and basic file structure are checked. Files are stored outside the public web root using generated storage keys; user-provided filenames are metadata only. The local filesystem adapter is intended for development. Production deployment should use private object storage.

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

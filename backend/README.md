# Knowbase backend

FastAPI service for authentication, knowledge-base management, private document storage, ingestion, retrieval, and AI orchestration.

## Requirements
- Python 3.12+
- PostgreSQL 16 with pgvector

## Local setup
From the repository root:

```bash
cp .env.example .env
docker compose up -d db
cd backend
python -m venv .venv
pip install -e ".[dev]"
alembic upgrade head
uvicorn app.main:app --reload
```

API: http://localhost:8000. OpenAPI docs: /docs.

## Endpoints
- POST /api/v1/auth/register — create an account.
- POST /api/v1/auth/login — authenticate.
- POST /api/v1/auth/refresh — rotate refresh token.
- POST /api/v1/auth/logout — revoke refresh token.
- GET /api/v1/auth/me — current account.
- POST /api/v1/knowledge-bases — create a knowledge base.
- GET /api/v1/knowledge-bases — list owned knowledge bases.
- GET /api/v1/knowledge-bases/{id} — read an owned knowledge base.
- POST /api/v1/knowledge-bases/{id}/documents — upload PDF, DOCX, TXT, or Markdown.
- GET /api/v1/knowledge-bases/{id}/documents — list documents.
- GET /api/v1/documents/{id} — read document metadata.
- POST /api/v1/documents/{id}/process — extract text and create chunks.
- GET /api/v1/documents/{id}/chunks — inspect extracted chunks.
- POST /api/v1/documents/{id}/embed — generate vector embeddings for extracted chunks.
- POST /api/v1/knowledge-bases/{id}/search — semantic search within an owned knowledge base.
- DELETE /api/v1/documents/{id} — delete the document and associated chunks.

PyMuPDF extracts PDFs, python-docx extracts DOCX files, and UTF-8 decoding handles TXT/Markdown. Chunk size and overlap are configurable. Processing currently runs synchronously in the API process; durable background jobs are planned.

Uploads are limited to 20 MiB by default. Files use generated private storage keys; production should use private object storage.

## Semantic search
M6 stores 1,536-dimensional vectors in PostgreSQL using pgvector and OpenAI's `text-embedding-3-small` model. Set `EMBEDDING_API_KEY` in your local `.env` file, then restart the API. After processing a document, call its `/embed` endpoint. Search a knowledge base with a JSON body such as `{"query":"How do I reset my password?","limit":5}`. Results include source document names, chunk indexes, optional PDF page numbers, and cosine similarity scores. The database migration creates a cosine HNSW index. Semantic search requires PostgreSQL with the pgvector extension; SQLite is used only for non-vector unit tests.

## Checks
Run from backend/: `pytest`, `ruff check .`, and `ruff format --check .`.

## Migrations
Run `alembic upgrade head`. Import new SQLAlchemy model modules in Alembic's env.py before generating migrations.

## Health
- GET /health and /api/v1/health: liveness.
- GET /health/ready and /api/v1/health/ready: database readiness.

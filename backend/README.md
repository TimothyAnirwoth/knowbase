# Knowbase backend

FastAPI service for authentication, knowledge-base management, private document storage, ingestion, retrieval, and grounded AI question answering.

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
- POST /api/v1/knowledge-bases/{id}/search — semantic search within a knowledge base.
- POST /api/v1/knowledge-bases/{id}/ask — answer a question using retrieved document evidence.
- DELETE /api/v1/documents/{id} — delete a document and associated chunks.

## Ingestion and retrieval
PyMuPDF extracts PDFs, python-docx extracts DOCX files, and UTF-8 decoding handles TXT/Markdown. Text is normalized and split into overlapping chunks. Processing currently runs synchronously in the API process; durable background jobs are planned.

Uploads are limited to 20 MiB by default. Files use generated private storage keys; production should use private object storage.

M6 stores 1,536-dimensional vectors in PostgreSQL using pgvector and OpenAI's `text-embedding-3-small`. Set `EMBEDDING_API_KEY`, process a document, then call its `/embed` endpoint. Semantic search and question answering require PostgreSQL with pgvector.

## Grounded question answering (M7)
Configure `LLM_API_KEY` and optionally `LLM_MODEL` (default `gpt-4.1-mini`). The ask endpoint retrieves the most similar embedded chunks from the selected knowledge base, sends those excerpts as untrusted context to the model, and returns the answer with validated source references. If no chunks are available, it returns an explicit insufficient-evidence response without calling the language model. Model-provided source IDs are checked against retrieved sources before being returned.

Example request:

```json
{"question":"What is the refund policy?","limit":5}
```

The endpoint is stateless: conversation history, streaming, and retrieval evaluation are future milestones. The model may still produce incorrect answers, so source excerpts should be inspected for important decisions.

## Checks
Run from backend/: `pytest`, `ruff check .`, and `ruff format --check .`.

## Migrations
Run `alembic upgrade head`. Import new SQLAlchemy model modules in Alembic's env.py before generating migrations.

## Health
- GET /health and /api/v1/health: liveness.
- GET /health/ready and /api/v1/health/ready: database readiness.

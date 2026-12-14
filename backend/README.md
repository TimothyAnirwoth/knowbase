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
- POST /api/v1/documents/{id}/process — enqueue durable background extraction and return HTTP 202.
- GET /api/v1/documents/{id}/chunks — inspect extracted chunks.
- POST /api/v1/documents/{id}/embed — generate vector embeddings for extracted chunks.
- POST /api/v1/knowledge-bases/{id}/search — semantic search within a knowledge base.
- POST /api/v1/knowledge-bases/{id}/ask — answer a question using retrieved document evidence.
- POST /api/v1/knowledge-bases/{id}/conversations — create a persistent conversation.
- GET /api/v1/knowledge-bases/{id}/conversations — list conversations.
- GET /api/v1/conversations/{id}/messages — retrieve saved message history.
- POST /api/v1/conversations/{id}/messages — ask a question and save both messages.
- DELETE /api/v1/conversations/{id} — delete a conversation and its messages.
- DELETE /api/v1/documents/{id} — delete a document and associated chunks.

## Ingestion and retrieval
PyMuPDF extracts PDFs, python-docx extracts DOCX paragraphs and tables, and UTF-8 decoding handles TXT/Markdown. Text is normalized and split into overlapping chunks. Processing is queued in PostgreSQL and executed by a separate worker. The worker claims jobs using row locks (`SKIP LOCKED`), retries failures up to three attempts, and recovers jobs left processing for more than ten minutes. Repeated process requests do not create duplicate active jobs.

Uploads are limited to 20 MiB by default. Files use generated private storage keys; production should use private object storage.

M6 stores 1,536-dimensional vectors in PostgreSQL using pgvector and OpenAI's `text-embedding-3-small`. Set `EMBEDDING_API_KEY`, process a document, then call its `/embed` endpoint. Semantic search and question answering require PostgreSQL with pgvector.

## Grounded question answering (M7)
Configure `LLM_API_KEY` and optionally `LLM_MODEL` (default `gpt-4.1-mini`). The ask endpoint retrieves the most similar embedded chunks from the selected knowledge base, sends those excerpts as untrusted context to the model, and returns the answer with validated source references. If no chunks are available, it returns an explicit insufficient-evidence response without calling the language model. Model-provided source IDs are checked against retrieved sources before being returned.

Example request:

```json
{"question":"What is the refund policy?","limit":5}
```

## Conversation persistence (M8)
Create a conversation under a knowledge base, then post questions to its messages endpoint. Both the user question and generated assistant answer are stored, including source references for the assistant response. History is available through the messages endpoint. Conversation access is restricted to its owner, and deletion removes its messages.

Conversation follow-up questions include up to eight recent turns as untrusted context for query interpretation and retrieval. Retrieved document chunks remain the only factual evidence used for answers.

## Background worker (M10)

The API and worker share the private uploads volume. With Docker Compose, start the stack using `docker compose up --build -d`; run database migrations with `docker compose exec api alembic upgrade head` before processing documents. The worker polls PostgreSQL every two seconds. For a local Python setup, start a second terminal in `backend/` and run `python -m app.worker`. Jobs are stored in PostgreSQL, so queued work survives API restarts. The worker uses a ten-minute processing lease to recover abandoned jobs; failed jobs are retried up to three times before the document is marked failed. Check document status through `GET /api/v1/documents/{id}`.

## Checks
Run from backend/: `pytest`, `ruff check .`, and `ruff format --check .`.

## Migrations
Run `alembic upgrade head`. New SQLAlchemy models must be imported in `app/models/__init__.py` so Alembic can discover them.

## Health
- GET /health and /api/v1/health: liveness.
- GET /health/ready and /api/v1/health/ready: database readiness.

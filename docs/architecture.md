# Architecture

## 1. System overview

Knowbase uses a client–API–data architecture. The Next.js frontend is responsible for the user experience. FastAPI exposes the application API and coordinates domain services. PostgreSQL stores application records and vector embeddings.

```text
Browser
  |
  v
Next.js frontend
  |
  | HTTPS / JSON (versioned API)
  v
FastAPI application
  |-- Authentication and authorization
  |-- Knowledge-base and document services
  |-- Ingestion and extraction pipeline
  |-- Chunking and embedding orchestration
  |-- Retrieval and answer generation
  |
  +------> PostgreSQL + pgvector
  |
  +------> Object storage (document binaries; adapter to be selected)
  |
  +------> Embedding / LLM provider (provider adapter)
```

## 2. Backend boundaries

Organize the backend by responsibility:

- **API layer:** request validation, response serialization, dependency injection.
- **Application layer:** use cases such as creating a knowledge base, ingesting a document, and asking a question.
- **Domain layer:** core entities, rules, and interfaces.
- **Infrastructure layer:** SQLAlchemy repositories, storage adapters, model-provider clients, and background execution.

Route handlers should remain thin. Provider-specific code must be behind interfaces so providers can be changed without rewriting domain logic.

## 3. Document ingestion lifecycle

1. Authenticate the user and authorize access to the target knowledge base.
2. Validate file type, size, and upload metadata.
3. Store the original binary in private object storage.
4. Create a document record and ingestion job.
5. Extract text using a format-specific extractor.
6. Normalize text and split it into traceable chunks.
7. Generate embeddings for chunks.
8. Persist chunks, embeddings, and processing status.
9. Mark the document ready or record a safe, actionable failure state.

Ingestion must be idempotent where practical. A failed job should be retryable without creating duplicate chunks.

## 4. Question-answering lifecycle

1. Authenticate the user and verify knowledge-base access.
2. Validate the question and conversation context.
3. Embed the query.
4. Retrieve relevant chunks only from authorized knowledge bases.
5. Build a bounded context from retrieved passages.
6. Ask the configured language model to answer using that context.
7. Return the answer with source references and retrieval metadata.
8. Persist the conversation and answer according to retention rules.

The system must not present unsupported model output as document-backed fact. When evidence is insufficient, it should say so.

## 5. Data and isolation

Every user-owned resource must have an explicit ownership or membership relationship. Queries must scope retrieval to the authorized knowledge base before similarity ranking. Authorization must not rely on frontend filtering.

## 6. Initial deployment shape

Local development uses Docker Compose for PostgreSQL with the pgvector extension. The API and frontend can run locally during early development. Production deployment will separate web, API, database, and private file storage.

## 7. Architectural decisions

- PostgreSQL is the system of record.
- pgvector provides the initial vector-search capability.
- SQLAlchemy 2.x and Alembic manage persistence and schema evolution.
- Database-backed jobs are sufficient for the first ingestion implementation; a dedicated queue can be introduced when workload justifies it.
- External AI providers are accessed through backend adapters; API keys never reach the browser.

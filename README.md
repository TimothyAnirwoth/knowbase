# Knowbase

**Knowbase** is an AI-powered document intelligence and knowledge management platform. It lets people organize documents into knowledge bases, ask natural-language questions, and receive grounded answers with references to their source material.

> Project status: functional early-development build; not production-ready.

## Product goals

- Upload and organize documents into isolated knowledge bases.
- Extract and normalize document text in durable background jobs.
- Retrieve relevant passages using semantic search.
- Generate answers grounded in retrieved source passages.
- Cite sources so users can inspect supporting material.
- Keep conversations, permissions, and document access auditable.
- Evaluate retrieval quality, answer quality, and citation accuracy.

## Architecture

- **Frontend:** Next.js, React, TypeScript.
- **Backend API:** Python, FastAPI, Pydantic.
- **Persistence:** PostgreSQL, SQLAlchemy 2.x, Alembic.
- **Vector retrieval:** pgvector.
- **Document processing:** PyMuPDF, python-docx, PostgreSQL-backed worker queue.
- **Authentication:** JWT access tokens, rotating refresh tokens, Argon2 password hashing.
- **Operations:** Docker Compose and GitHub Actions.

The backend owns authorization, document processing, retrieval, and AI orchestration. The frontend communicates with it through a versioned HTTP API.

## Repository layout

```text
knowbase/
├── backend/              # FastAPI API and worker
├── frontend/             # Next.js application
├── docs/                 # Architecture and operational documentation
├── .github/workflows/    # CI
├── .env.example
├── docker-compose.yml
└── README.md
```

## Local development

Requirements: Git, Docker with Compose, Node.js 22+, and Python 3.12+.

1. Clone the repository and copy `.env.example` to `.env`.
2. Set local database and signing secrets, plus server-side OpenAI keys for embeddings and question answering.
3. Start the database, API, and worker:

   ```bash
   docker compose up --build -d
   docker compose exec api alembic upgrade head
   ```

4. Start the frontend:

   ```bash
   cd frontend
   npm ci
   cp .env.example .env.local
   npm run dev
   ```

5. Open http://localhost:3000.

See [Deployment and operations](docs/deployment.md) for health checks, logs, and the complete local workflow. Never put provider keys in frontend environment variables.

## Implemented capabilities

- Account registration, login, logout, and rotating refresh tokens.
- Knowledge-base creation and owner-scoped access.
- PDF, DOCX, TXT, and Markdown upload.
- Durable PostgreSQL job queue with a separate worker, retries, and stale-job recovery.
- Text extraction, chunking, embeddings, and pgvector semantic search.
- Grounded AI answers with source references.
- Persistent conversations with recent-message context.
- Next.js interface for authentication, document workflows, and conversations.

## Engineering principles

- Enforce authorization on the server for every knowledge-base resource.
- Treat uploaded files and extracted content as untrusted input.
- Never expose secrets or raw internal errors to clients.
- Ground generated answers in retrieved content and make missing evidence explicit.
- Test critical behavior, especially permissions, ingestion, retrieval, and citations.

## Documentation

- [Architecture](docs/architecture.md)
- [Database design](docs/database-design.md)
- [API reference](docs/api-reference.md)
- [Security](docs/security.md)
- [Deployment and operations](docs/deployment.md)

## License

This project is under active development. Licensing will be specified before public distribution.

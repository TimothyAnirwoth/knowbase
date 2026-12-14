# Knowbase

**Knowbase** is an AI-powered document intelligence and knowledge management platform. It lets people organize documents into knowledge bases, ask natural-language questions, and receive grounded answers with references to their source material.

> Project status: foundation / early development.

## Product goals

- Upload and organize documents in isolated knowledge bases.
- Extract and normalize document text.
- Retrieve relevant passages using semantic search.
- Generate answers grounded in retrieved source passages.
- Cite sources so users can inspect the supporting material.
- Keep conversations, permissions, and document access auditable.
- Evaluate retrieval quality, answer quality, and citation accuracy.

## Architecture

Knowbase is a modular full-stack application:

- **Frontend:** Next.js, React, TypeScript.
- **Backend API:** Python, FastAPI, Pydantic.
- **Persistence:** PostgreSQL, SQLAlchemy 2.x, Alembic.
- **Vector retrieval:** pgvector.
- **Document processing:** PyMuPDF and python-docx.
- **Authentication:** JWT access tokens and Argon2 password hashing.
- **Operations:** Docker Compose and GitHub Actions.

The backend owns authorization, document processing, retrieval, and AI orchestration. The frontend communicates with it through a versioned HTTP API.

## Repository layout

```text
knowbase/
├── backend/              # FastAPI service
├── frontend/             # Next.js application
├── docs/                 # Architecture and engineering decisions
├── .github/workflows/    # CI workflows
├── .env.example          # Local environment variable template
├── .gitignore
├── docker-compose.yml
└── README.md
```

## Local development

Prerequisites: Git, Docker with Compose, Node.js (LTS), and Python 3.12+.

1. Clone the repository.
2. Copy `.env.example` to `.env` and provide local values.
3. Start infrastructure with `docker compose up -d`.
4. Follow the backend and frontend setup instructions in their respective directories as those applications are implemented.

### Frontend\n\nThe Next.js application runs separately from the API:\n\n```bash\ncd frontend\nnpm install\ncp .env.example .env.local\nnpm run dev\n```\n\nSet `NEXT_PUBLIC_API_URL` to the versioned FastAPI API root. Configure `FRONTEND_ORIGIN` in the backend environment to the frontend origin (default `http://localhost:3000`). The frontend currently includes account registration/sign-in, knowledge-base management, document upload and processing controls, and persistent AI conversations.\n\nFor the API, run `docker compose up -d` from the repository root and follow the backend README for migrations and worker startup. Configure provider keys in the backend `.env`; never place them in frontend variables.

## Engineering principles

- Keep business logic out of HTTP route handlers.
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

## License

This project is currently under active development. Licensing will be specified before public distribution.

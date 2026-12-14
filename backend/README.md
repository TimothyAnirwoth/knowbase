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
uvicorn app.main:app --reload
```

API: http://localhost:8000. OpenAPI docs: /docs.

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

Import new SQLAlchemy model modules before generating migrations.

## Health endpoints
- GET /health and /api/v1/health: process liveness.
- GET /health/ready and /api/v1/health/ready: database readiness.

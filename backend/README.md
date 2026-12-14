# Knowbase backend

FastAPI service. The backend owns authentication, authorization, document ingestion, retrieval, and AI orchestration.

## Planned structure

```text
backend/
├── app/
│   ├── api/v1/
│   ├── core/
│   ├── db/
│   ├── domain/
│   ├── schemas/
│   ├── services/
│   └── main.py
├── alembic/
├── tests/
├── pyproject.toml
└── README.md
```

The application implementation and dependency set will be introduced in the backend foundation milestone. Use Python 3.12+ and keep configuration in environment variables.

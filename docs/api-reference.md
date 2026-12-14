# API reference

The API is versioned under `/api/v1`. FastAPI's generated OpenAPI document at `/docs` is authoritative for the running service.

## Conventions
- JSON request and response bodies unless an endpoint explicitly handles file upload.
- Bearer access token for authenticated routes.
- UUID identifiers.
- UTC timestamps in ISO 8601 format.
- Server-side ownership checks for user-owned resources.

## Implemented endpoints

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | Liveness check |
| GET | `/health/ready` | Database readiness |
| POST | `/api/v1/auth/register` | Create an account |
| POST | `/api/v1/auth/login` | Authenticate |
| POST | `/api/v1/auth/refresh` | Rotate refresh token |
| POST | `/api/v1/auth/logout` | Revoke refresh token |
| GET | `/api/v1/auth/me` | Current user |
| GET / POST | `/api/v1/knowledge-bases` | List or create knowledge bases |
| GET | `/api/v1/knowledge-bases/{id}` | Read an owned knowledge base |
| GET / POST | `/api/v1/knowledge-bases/{id}/documents` | List or upload documents |
| GET / DELETE | `/api/v1/documents/{id}` | Read metadata or delete a document |

## Upload constraints
PDF, DOCX, UTF-8 TXT, and Markdown files are accepted. The default maximum upload size is 20 MiB. Uploaded files are stored privately and are not exposed through static public URLs.

## Planned endpoint groups
- Document ingestion status and retry operations.
- Questions and conversations within a knowledge base.
- Source references for grounded answers.

## Error shape
FastAPI validation and HTTP errors currently use the standard response format. The API will adopt a consistent error envelope as request tracing and centralized exception handling are introduced.

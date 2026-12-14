# API reference

The API is versioned under `/api/v1`. This is the planned contract; endpoints become available as their milestones are implemented.

## Conventions

- JSON request and response bodies unless an endpoint explicitly handles file upload.
- Bearer access token for authenticated routes.
- UUID identifiers.
- UTC timestamps in ISO 8601 format.
- Consistent validation and error response shapes.
- Pagination for collection endpoints.

## Initial endpoint groups

| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | Liveness check |
| POST | `/api/v1/auth/register` | Create an account |
| POST | `/api/v1/auth/login` | Authenticate |
| POST | `/api/v1/auth/refresh` | Rotate refresh token |
| POST | `/api/v1/auth/logout` | Revoke refresh token |
| GET | `/api/v1/users/me` | Current user |
| GET / POST | `/api/v1/knowledge-bases` | List or create knowledge bases |
| GET / PATCH / DELETE | `/api/v1/knowledge-bases/{id}` | Read, update, or delete a knowledge base |
| GET / POST | `/api/v1/knowledge-bases/{id}/documents` | List or upload documents |
| GET / DELETE | `/api/v1/documents/{id}` | Read metadata or delete a document |
| GET | `/api/v1/documents/{id}/status` | Ingestion status |
| POST | `/api/v1/knowledge-bases/{id}/questions` | Ask a question |
| GET | `/api/v1/conversations` | List conversations |
| GET | `/api/v1/conversations/{id}` | Read conversation and source references |

## Error shape

Use a predictable envelope, for example:

```json
{
  "error": {
    "code": "RESOURCE_NOT_FOUND",
    "message": "The requested resource was not found.",
    "request_id": "..."
  }
}
```

Do not return stack traces, SQL details, secrets, or provider error payloads to clients.

## OpenAPI

FastAPI will generate the OpenAPI document from implemented routes. The generated schema is authoritative for the running API; this document describes intended endpoint groups only.

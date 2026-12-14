# API reference

The API is versioned under `/api/v1`. FastAPI's generated OpenAPI document at `/docs` is authoritative for the running service.

## Conventions
- JSON request and response bodies unless an endpoint explicitly handles file upload.
- Browser authentication uses HttpOnly access and refresh cookies; tokens are not returned in JSON.
- Cookie-authenticated state-changing requests require the CSRF token returned by `GET /auth/csrf` in the `X-CSRF-Token` header.
- UUID identifiers and UTC timestamps.
- Server-side ownership checks for user-owned resources.

## Implemented endpoints
| Method | Endpoint | Purpose |
|---|---|---|
| GET | `/health` | Liveness check |
| GET | `/health/ready` | Database readiness |
| GET | `/api/v1/auth/csrf` | Initialize/read the CSRF token cookie |
| POST | `/api/v1/auth/register` | Create an account and set session cookies |
| POST | `/api/v1/auth/login` | Authenticate and set session cookies |
| POST | `/api/v1/auth/refresh` | Rotate refresh cookie and renew access cookie |
| POST | `/api/v1/auth/logout` | Revoke refresh session and clear cookies |
| GET | `/api/v1/auth/me` | Current user |
| GET / POST | `/api/v1/knowledge-bases` | List or create knowledge bases |
| GET | `/api/v1/knowledge-bases/{id}` | Read an owned knowledge base |
| GET / POST | `/api/v1/knowledge-bases/{id}/documents` | List or upload documents |
| GET / DELETE | `/api/v1/documents/{id}` | Read metadata or delete a document |
| POST | `/api/v1/documents/{id}/process` | Queue background extraction (HTTP 202) |
| GET | `/api/v1/documents/{id}/chunks` | List extracted chunks |
| POST | `/api/v1/documents/{id}/embed` | Generate embeddings for extracted chunks |
| POST | `/api/v1/knowledge-bases/{id}/search` | Search a knowledge base by semantic similarity |
| POST | `/api/v1/knowledge-bases/{id}/ask` | Generate a grounded answer without saving chat history |
| POST | `/api/v1/knowledge-bases/{id}/conversations` | Create a persistent conversation |
| GET | `/api/v1/knowledge-bases/{id}/conversations` | List conversations in a knowledge base |
| GET | `/api/v1/conversations/{id}/messages` | Retrieve conversation history |
| POST | `/api/v1/conversations/{id}/messages` | Ask a question and persist the user/assistant messages |
| DELETE | `/api/v1/conversations/{id}` | Delete a conversation and its messages |

## Upload and ingestion
PDF, DOCX, UTF-8 TXT, and Markdown files are accepted, up to 20 MiB by default. Files are stored privately.

Processing is explicitly triggered after upload and returns HTTP 202 once a durable PostgreSQL job is queued. A separate worker claims jobs with `FOR UPDATE SKIP LOCKED`, extracts PDF text and page numbers with PyMuPDF, DOCX paragraphs and tables with python-docx, and UTF-8 TXT/Markdown content, then stores ordered overlapping chunks. Document states are `uploaded`, `processing`, `ready`, and `failed`.

Chunk size and overlap are configurable through `CHUNK_SIZE_CHARS` and `CHUNK_OVERLAP_CHARS`. The worker retries failures up to three attempts and reclaims jobs left processing for more than ten minutes. Repeated requests while a job is queued or processing are idempotent. Job state is persisted in PostgreSQL; the API and worker must share the same private upload volume.

## Semantic retrieval and answering
The initial provider is OpenAI `text-embedding-3-small` with 1,536 dimensions. Set `EMBEDDING_API_KEY` and optionally `EMBEDDING_MODEL`. Generate embeddings only after a document reaches `ready`; the endpoint skips chunks already embedded with the configured model. Search and question answering embed the query, run cosine-distance ranking in pgvector, and scope retrieval to the requested knowledge base and authenticated owner.

Question answering additionally requires `LLM_API_KEY` and optionally `LLM_MODEL` (default `gpt-4.1-mini`). The model receives retrieved excerpts as untrusted context and is instructed to answer only from those excerpts. Returned source IDs are validated against the retrieved set. This reduces unsupported citations but does not guarantee factual correctness; users should inspect the returned excerpts.

## Conversation persistence (M8–M9)
Conversations belong to both a knowledge base and its authenticated owner. Each message stores its role, content, creation time, and (for assistant messages) a snapshot of source references. Posting a message invokes the same evidence-grounded retrieval and answering flow as the stateless ask endpoint, then persists the user question and assistant answer together. Conversation reads, writes, and deletion are owner-scoped; deleting a conversation cascades to its messages.

The latest eight prior turns are supplied as untrusted context to interpret follow-up questions and improve retrieval queries. Retrieved document chunks remain the only factual evidence for generated answers. Streaming and conversation rename/archive controls are future work.

## Errors
FastAPI validation and HTTP errors currently use the standard response format.

## Browser integration
The API enables credentialed CORS for the configured `FRONTEND_ORIGIN` (default `http://localhost:3000`). Set this to the exact browser origin used by the deployed frontend. The browser sends requests with credentials included and keeps no access or refresh token in JavaScript storage. It retrieves the CSRF token from `/auth/csrf` and sends it as `X-CSRF-Token` on state-changing requests. Access and refresh tokens are HttpOnly cookies; production cookies are Secure.

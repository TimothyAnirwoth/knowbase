# Database design

Implemented tables are tracked by Alembic migrations; planned entities will be added as features are built.

## Implemented core entities
| Entity | Purpose |
|---|---|
| users | Accounts and authentication identity |
| refresh_tokens | Hashed, revocable refresh-token records |
| knowledge_bases | User-owned document collections |
| documents | Original file metadata, private storage key, and ingestion state |
| document_chunks | Ordered extracted text segments with optional source page number |

## Planned entities
| Entity | Purpose |
|---|---|
| knowledge_base_members | Membership and role assignments |
| embedding records | Vector representation associated with a chunk and embedding model |
| ingestion_jobs | Durable background processing state, attempts, and safe error information |
| conversations | A user's conversation within a knowledge base |
| messages | User questions and assistant responses |
| message_sources | Links an answer to the chunks used as evidence |
| feedback | User feedback and evaluation signals |

## Relationships
- A user can own many knowledge bases.
- A knowledge base can contain many documents and members.
- A document belongs to one knowledge base and has ordered chunks after successful ingestion.
- A conversation belongs to a user and a knowledge base.
- An assistant message can reference multiple source chunks.

## Design requirements
- Use UUID primary keys for externally addressable entities.
- Store timestamps in UTC.
- Add indexes for foreign keys, ownership lookups, document status, and conversation ordering.
- Keep original file binaries outside PostgreSQL; store private storage keys in document records.
- Record extraction and embedding model versions to support reprocessing.
- Configure pgvector dimensions explicitly after selecting the embedding model.
- Apply authorization filters before vector similarity search.
- Avoid storing plaintext passwords, refresh tokens, or provider secrets.

## Document lifecycle
Documents move through `uploaded`, `processing`, `ready`, or `failed`. Extracted chunks cascade-delete with their document. Local filesystem storage is for development; production should use private object storage and background workers for long-running ingestion.

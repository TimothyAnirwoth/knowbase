# Database design

Implemented tables are tracked by Alembic migrations; planned entities will be added as features are built.

## Implemented core entities
| Entity | Purpose |
|---|---|
| users | Accounts and authentication identity |
| refresh_tokens | Hashed, revocable refresh-token records |
| knowledge_bases | User-owned document collections |
| documents | Original file metadata, private storage key, and ingestion state |
| document_chunks | Ordered extracted text segments, source page, and optional 1,536-dimensional embedding |

## Planned entities
| Entity | Purpose |
|---|---|
| knowledge_base_members | Membership and role assignments |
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
- The current vector column uses 1,536 dimensions for OpenAI `text-embedding-3-small`; changing dimensions requires a coordinated migration and model update.
- Use a cosine HNSW index for approximate nearest-neighbor retrieval.
- Apply authorization filters before vector similarity search.
- Avoid storing plaintext passwords, refresh tokens, or provider secrets.

## Document lifecycle
Documents move through `uploaded`, `processing`, `ready`, or `failed`. Extracted chunks cascade-delete with their document. Local filesystem storage is for development; production should use private object storage and background workers for long-running ingestion.

# Database design

This document describes the relational model. Implemented tables are tracked by Alembic migrations; planned entities will be added as their features are built.

## Implemented core entities

| Entity | Purpose |
|---|---|
| users | Accounts and authentication identity |
| refresh_tokens | Hashed, revocable refresh-token records |
| knowledge_bases | User-owned document collections |
| documents | Original file metadata, private storage key, and upload state |

## Planned entities

| Entity | Purpose |
|---|---|
| knowledge_base_members | Membership and role assignments |
| document_chunks | Extracted text segments with ordering and page/section metadata |
| embedding records | Vector representation associated with a chunk and embedding model |
| ingestion_jobs | Processing state, attempts, and safe error information |
| conversations | A user's conversation within a knowledge base |
| messages | User questions and assistant responses |
| message_sources | Links an answer to the chunks used as evidence |
| feedback | User feedback and evaluation signals |

## Relationships

- A user can own many knowledge bases.
- A knowledge base can contain many documents and members.
- A document belongs to one knowledge base and will have many chunks after ingestion is implemented.
- A conversation belongs to a user and a knowledge base.
- An assistant message can reference multiple source chunks.

## Design requirements

- Use UUID primary keys for externally addressable entities.
- Store timestamps in UTC.
- Add indexes for foreign keys, ownership lookups, document status, and conversation ordering.
- Keep original file binaries outside PostgreSQL; store private storage keys in document records.
- Record extraction and embedding model versions to support reprocessing.
- Use pgvector with an explicitly configured embedding dimension; do not assume dimensions until the embedding model is selected.
- Apply authorization filters before vector similarity search.
- Avoid storing plaintext passwords, refresh tokens, or provider secrets.

## Document lifecycle

Documents currently enter the `uploaded` state. Later ingestion milestones will add queued, processing, ready, and failed states. File binaries use generated storage keys in a private local adapter during development; production should use private object storage.

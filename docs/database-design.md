# Database design

This document describes the intended relational model. Exact columns and constraints will be finalized in migrations as features are implemented.

## Core entities

| Entity | Purpose |
|---|---|
| users | Accounts and authentication identity |
| refresh_tokens | Hashed, revocable refresh-token records |
| knowledge_bases | User-owned or shared document collections |
| knowledge_base_members | Membership and role assignments |
| documents | Original file metadata and ingestion state |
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
- A document belongs to one knowledge base and has many chunks.
- A chunk belongs to one document and may have one or more versioned embeddings over time.
- A conversation belongs to a user and a knowledge base.
- A conversation contains ordered messages.
- An assistant message can reference multiple source chunks.

## Design requirements

- Use UUID primary keys for externally addressable entities.
- Store timestamps in UTC.
- Add indexes for foreign keys, ownership lookups, document status, and conversation ordering.
- Use explicit uniqueness constraints for membership and idempotent ingestion.
- Keep original file binaries outside PostgreSQL; store private object-storage keys in document records.
- Record extraction and embedding model versions to support reprocessing.
- Use pgvector with an explicitly configured embedding dimension; do not assume dimensions until the embedding model is selected.
- Apply authorization filters before vector similarity search.
- Define deletion behavior for users, knowledge bases, documents, chunks, and associated files.
- Avoid storing plaintext passwords, refresh tokens, or provider secrets.

## Initial enums / states

Document processing should expose stable states such as `uploaded`, `queued`, `processing`, `ready`, and `failed`. Membership roles should begin with `owner`, `editor`, and `viewer`.

This is a logical design, not a production migration. Constraints and indexes must be enforced in the database as implementation proceeds.

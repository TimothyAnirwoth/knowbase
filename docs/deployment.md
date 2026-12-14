# Deployment and operations

Knowbase currently has a Docker Compose development stack. This document separates the repeatable local workflow from the work still required before a public production launch.

## Local full-stack run

Requirements: Docker Engine with Compose, Node.js 22+, and an OpenAI API key for embeddings and question answering.

1. Copy the environment template and set local secrets:

   ```bash
   cp .env.example .env
   ```

   Set `POSTGRES_PASSWORD` and `SECRET_KEY` to unique local values. Set `EMBEDDING_API_KEY` and `LLM_API_KEY`; they may use the same provider key, but keep them server-side.

2. Start PostgreSQL, API, and worker:

   ```bash
   docker compose up --build -d
   docker compose ps
   ```

3. Apply database migrations:

   ```bash
   docker compose exec api alembic upgrade head
   ```

4. Confirm API and database readiness:

   ```bash
   curl http://localhost:8000/api/v1/health/ready
   ```

   The API container health check also uses this database readiness endpoint. A healthy API does not mean the worker has processed a document; inspect worker logs separately:

   ```bash
   docker compose logs -f worker
   ```

5. Start the frontend in another terminal:

   ```bash
   cd frontend
   npm ci
   cp .env.example .env.local
   npm run dev
   ```

   Open http://localhost:3000. The frontend API URL should be `http://localhost:8000/api/v1`. The browser initializes a CSRF token and uses HttpOnly cookies for sessions.

6. To stop the services without deleting data:

   ```bash
   docker compose down
   ```

   To delete the local database and uploaded files as well, use `docker compose down -v`. This is destructive.

## Operational checks

- API liveness: `GET /api/v1/health`.
- API and database readiness: `GET /api/v1/health/ready`.
- Worker activity: `docker compose logs -f worker`.
- Migration state: `docker compose exec api alembic current`.
- Database migrations: `docker compose exec api alembic upgrade head`.

The API and worker must use the same PostgreSQL database and the same private upload volume. Do not run document processing with only the API container; the worker is responsible for queued jobs.

## Production launch blockers

The current repository is not production-ready. Do not expose this Compose configuration directly to the public internet.

Before a production launch:

1. **File storage:** implement and test a private object-storage adapter. The current local filesystem volume is suitable for development and a single-host pilot only.
2. **Network exposure:** place the API behind a TLS-terminating reverse proxy; do not expose PostgreSQL publicly. Restrict CORS to the exact deployed frontend origin. Keep frontend and API on the same site where possible so SameSite=Lax cookies work as configured.
3. **Secrets:** use a managed secret store, rotate all credentials, and ensure production secrets are never baked into images or committed. Production configuration rejects the known development signing key, weak signing keys, and the known local database password.
4. **Abuse controls:** add rate limits and quotas for login, registration, uploads, embeddings, and LLM requests. Add upload and request timeouts.
5. **Operations:** configure backups and restore tests, log retention, metrics, alerts, and a documented incident/recovery process.
6. **Verification:** run the full browser journey against a disposable PostgreSQL/pgvector environment, including two-user isolation, worker restarts, failed jobs, CSRF rejection, and refresh-token rotation.
7. **Deployment:** pin container images, scan backend images, configure resource limits, and document rollback and migration procedures.

Until these controls are implemented and tested, use the project as a local development build or controlled demo rather than a public multi-user service.

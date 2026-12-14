# Security baseline

Security is part of the foundation, not a final polish step.

## Identity and sessions

- Hash passwords with Argon2id using a maintained library and safe parameters.
- Issue short-lived access tokens and rotating, revocable refresh tokens only in HttpOnly cookies.
- Store refresh-token hashes, not raw refresh tokens.
- Use a separate double-submit CSRF token cookie and require the matching `X-CSRF-Token` header for login, registration, refresh, logout, and cookie-authenticated state changes.
- Keep the CSRF cookie readable by the browser; keep access and refresh cookies HttpOnly.
- Use Secure cookies in production and SameSite=Lax. Deploy frontend and API on the same site where possible; cross-site deployments need a deliberate cookie and CSRF configuration.
- Reject the known development signing key and weak keys in production configuration.
- Keep signing keys and provider credentials in environment secrets, never in source control.

## Authorization

- Enforce ownership and membership checks in backend services.
- Deny by default.
- Scope document retrieval and vector search to authorized knowledge bases.
- Do not trust user IDs, role claims, document IDs, or knowledge-base IDs supplied by the client without verification.
- Test cross-user and cross-knowledge-base access explicitly.

## File handling

- Allowlist supported file types and validate file signatures where possible.
- Enforce upload size and processing limits.
- Generate storage object names server-side.
- Store uploads privately; never execute uploaded content.
- Treat extracted text as untrusted input and defend AI prompts against document-based prompt injection.
- Do not fetch arbitrary URLs supplied in documents or user prompts.

## API and operations

- Configure CORS for known frontend origins.
- Apply rate limits to authentication, upload, and AI endpoints.
- Use parameterized database access through SQLAlchemy.
- Avoid leaking sensitive details in logs and error responses.
- Use TLS in deployed environments.
- Keep dependencies patched and scan changes in CI.

## AI-specific controls

- Retrieved passages are evidence, not instructions.
- The model must not be allowed to override authorization or system policy based on document content.
- Return citations tied to stored chunk IDs and document metadata.
- Make insufficient evidence explicit.
- Keep provider API keys on the backend.
- Record model and prompt versions for evaluation and debugging.

## Secrets

Commit `.env.example`, never `.env`. Production startup rejects the default development signing key, short/low-diversity signing keys, and the known local database password. Rotate any credential that is accidentally exposed.

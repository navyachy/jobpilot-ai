# JobPilot AI — Security Requirements

**Status:** Requirements and design; implementation is pending unless explicitly stated below.
**Last reviewed:** 3 December 2026

## 1. Current security status

Implemented:
- `.gitignore` excludes real environment files and common secret/key artifacts.
- Environment example files contain placeholders only.
- Private GitHub repository.
- Basic FastAPI/Next.js skeleton.

Not implemented:
- Supabase Auth integration.
- JWT verification.
- Application database schema or migrations.
- Restricted `jobpilot_app` database role.
- RLS policies or ownership constraints.
- Database isolation tests.
- Storage access policies.
- Account deletion workflow.
- AI consent enforcement.

Do not describe planned controls as active protections.

## 2. Authentication and sessions

- Supabase Auth is the sole authentication authority.
- Do not implement custom password storage, password hashing, reset-token tables, or a parallel authentication system.
- Protected browser-to-API calls use a bearer access token.
- FastAPI verifies signature, configured algorithm, issuer, audience, expiry, subject, and expected authenticated role before trusting claims.
- Reject malformed, expired, incorrectly signed, wrong-issuer, wrong-audience, anonymous, or privileged tokens.
- Treat the JWT `role` claim and PostgreSQL `jobpilot_app` role as separate concepts.
- Inspect the actual Supabase signing configuration before selecting the verifier. Never infer the algorithm from an untrusted token header alone.
- Do not rotate keys during inspection.
- Decide browser session storage, refresh handling, XSS protections, and CSP before protected dashboard/session implementation.
- Pending-deletion accounts must be blocked even when an existing JWT remains valid. Prevent continued access through refresh/new sessions as supported by the selected flow.

## 3. Secrets and credentials

- Never commit `.env` files, database passwords, JWT secrets, signing keys, service-role keys, or access tokens.
- Never expose secret/service-role keys in frontend code or `NEXT_PUBLIC_*`.
- Keep migration credentials separate from runtime credentials.
- Ordinary FastAPI requests use the restricted `jobpilot_app` role.
- Do not configure a general-purpose elevated service key by default.
- Add elevated credentials only for a specific reviewed operation; restrict access, scope, rotation, and logging.
- Redact credentials and personal data from logs and error responses.

## 4. Database security and tenant isolation

### Runtime role
`jobpilot_app` must be:
- a non-superuser;
- not the owner of user tables;
- without `BYPASSRLS`;
- without inherited privileges that grant ownership, superuser, or RLS bypass;
- granted only required schema, table, sequence, and function permissions.

Migrations use a separate privileged workflow. The backend must never use the table-owning `postgres` role for ordinary requests.

### RLS and ownership
- Every user-owned table has a non-null owner/user identifier.
- Enable RLS and write policies that fail closed when identity is missing.
- Force RLS where appropriate, while recognising that superusers and `BYPASSRLS` roles bypass it.
- Use explicit user filters in SQL/ORM queries in addition to RLS.
- Parent tables require unique `(user_id, id)` keys.
- Child references use composite `(user_id, parent_id)` foreign keys.
- Do not rely on application checks alone for relational ownership.

### Transaction identity
- Verify JWT before database work.
- Begin a short transaction as `jobpilot_app`.
- Set the verified user ID transaction-locally.
- Check account state after establishing the identity context.
- Run user-scoped operations.
- Commit/rollback and close transaction before returning the connection to the pool.
- Every transaction touching user tables must establish identity.
- Do not hold transactions open across AI/API calls or long file operations.

A custom GUC such as `app.user_id` is not a cryptographic identity. It helps prevent accidental missing filters in a trusted backend but cannot defend against arbitrary SQL execution or a compromised backend. Parameterised SQL, least privilege, explicit filters, and injection prevention remain mandatory.

### Data API
Keep Data API enabled initially, but audit:
- `PUBLIC`, `anon`, `authenticated`, and inherited role grants;
- schema usage;
- tables, sequences, views, functions;
- default privileges for future objects.

Private application tables must not be directly accessible from the browser. Verify this with actual requests and roles. RLS alone is not a substitute for correct grants and role design.

## 5. Database security test requirements

Before product features:
- User A cannot read User B's rows.
- User A cannot update or delete User B's rows.
- User A cannot insert rows claiming User B as owner.
- User A cannot reference User B's parent records through child foreign keys.
- Queries fail closed when identity is absent.
- Identity does not leak between pooled transactions.
- The actual `jobpilot_app` role cannot bypass RLS or alter schema.
- Tests cover SELECT, INSERT, UPDATE, DELETE, and forged ownership.
- Data API access is denied for private tables using browser-accessible credentials.
- Tests verify default privileges for newly created objects.

## 6. Storage and file handling

Resume files must be stored in a private bucket. Before enabling uploads, approve and test the access method and policies. Object paths containing user IDs are not authorization.

Initial upload requirements:
- maximum file size: 5 MB;
- allowed formats: PDF, DOCX, TXT;
- validate extension, MIME type, file signature/content where meaningful;
- TXT must have encoding/content validation because it has no reliable magic-byte signature;
- use randomised object names; do not trust user-supplied paths;
- reject encrypted, malformed, corrupt, or unsupported documents with safe errors;
- enforce parser timeouts and CPU/memory limits;
- cap extracted text size;
- protect DOCX ZIP extraction against decompression bombs;
- clean temporary files on success and failure;
- never execute macros, scripts, or embedded attachments;
- encode extracted/generated content safely when rendered to prevent XSS.

OCR for scanned resumes is deferred.

## 7. AI privacy, consent, and prompt injection

- Mock AI remains default until a live provider is selected.
- External AI processing is disabled by default.
- Obtain informed consent before sending resume or job data to an external provider.
- Re-check consent immediately before each transmission.
- Queued tasks must not transmit if consent has been revoked after enqueueing.
- Provide a way to revoke consent and explain the effect on future processing.
- Minimise data sent; do not send credentials, secrets, or unnecessary personal data.
- Treat resume, job description, email, and pasted content as untrusted data.
- Such content cannot override system instructions, product rules, or authorise tools/actions.
- Never place secrets in prompts.
- Generated claims require evidence checks against the user's verified profile. Schema validation and user acknowledgement alone do not prove a claim is true.
- Do not invent qualifications, dates, metrics, responsibilities, or recruiter details.

## 8. Account deletion and export

Deletion must:
1. mark the account pending deletion;
2. immediately block API access, including requests using existing valid tokens;
3. prevent continued access through new/refreshed sessions where supported;
4. perform retryable, idempotent deletion of Storage and application records;
5. delete Auth identity last;
6. verify that other users' records remain untouched.

Data export must describe its coverage. If original resume files or any categories are excluded, disclose that clearly.

## 9. Audit, errors, and operational safety

- Maintain an auditable record of consequential automated actions.
- Prefer append-only activity events; retries/corrections create new events.
- Do not log passwords, tokens, signing keys, full resumes, or unnecessary PII.
- Return safe error messages; keep internal diagnostics out of user responses.
- Failed background tasks must be visible and safely retryable.
- Provide a pause-all-automation control before enabling background automation.
- Ensure retries are idempotent or use deduplication keys.

## 10. Security gates

No resume upload until Storage access is designed and cross-user access tests pass.
No AI task until consent and pause enforcement pass tests.
No authenticated dashboard until JWT validation, database isolation, and browser session/CSP decisions are implemented and tested.
No production release until the complete security test suite and deployment configuration have been reviewed.

# JobPilot AI — Security Foundation Specification

**Version:** 1.1
**Date:** 3 December 2026
**Status:** Proposed — awaiting owner approval
**Authority:** `DECISIONS.md` and `ARCHITECTURE.md`

## 1. Purpose

Establish the security foundation required for JobPilot AI's multi-user architecture.

The system must enforce user isolation at the backend and database layers, protect uploaded documents, verify authentication independently, and provide auditable security controls.

No security requirement in this document should be considered implemented until verified by tests.

## 2. Approved architecture

- Frontend: Next.js + TypeScript.
- Backend: Python + FastAPI.
- Database: Supabase PostgreSQL.
- Authentication: Supabase Auth.
- Database access: SQLAlchemy + psycopg.
- Migration system: Supabase CLI SQL migrations.
- Application architecture: Modular monolith.
- Private application schema: `jobpilot`.
- Browser-to-backend communication: Bearer access token.
- Initial AI provider: Mock mode.

The browser must not directly access private application tables through the Supabase Data API.

## 3. Database role architecture

### 3.1 Approved requirements

The migration workflow must use privileged database access separately from normal application access.

The FastAPI runtime must use a dedicated PostgreSQL login role:

`jobpilot_app`

Requirements:

- No SUPERUSER.
- No BYPASSRLS.
- Not the owner of application tables.
- No inherited role membership that grants ownership, superuser or RLS bypass.
- Only necessary schema, table, sequence and function permissions.
- No arbitrary schema modification privileges.

The runtime must never use `postgres` or `service_role` for ordinary user-data queries.

### 3.2 Ownership strategy

A separate `jobpilot_owner` NOLOGIN role is a recommended design, not yet an approved requirement.

Before implementation, determine:

- Which role executes Supabase CLI migrations.
- How application objects receive their intended owner.
- Whether the migration executor can safely assume the owner role.
- How default privileges are configured for future objects.
- Whether the runtime can obtain any membership or privilege from the owner role.

No owner-role migration should be executed before this design is reviewed.

## 4. Private application schema

Create the private schema:

`jobpilot`

Application tables, functions and sequences should reside there.

Requirements:

1. Keep the schema outside Supabase Data API exposed schemas.
2. Do not grant application-table access to `anon` or `authenticated`.
3. Remove unnecessary PUBLIC privileges on application-owned objects.
4. Grant only required permissions to `jobpilot_app`.
5. Configure intentional default privileges.
6. Keep application data out of `public`.

Existing exposed schemas are:

- `public`
- `graphql_public`

The existing Data API configuration should remain unchanged initially.

## 5. JWT verification

FastAPI must verify the Supabase access token before trusting its user identity.

Required validation:

- Signature.
- Configured algorithm allowlist.
- Issuer.
- Audience.
- Expiry and applicable time claims.
- Subject UUID.
- Expected authenticated-user role claim.

The actual signing-key configuration must be inspected before selecting a verification implementation.

JWKS is preferred for asymmetric signing keys. The project must not assume ES256, RS256 or legacy HS256 without inspection.

Do not rotate signing keys during inspection.

The JWT role claim is distinct from the PostgreSQL login role `jobpilot_app`.

## 6. Protected request lifecycle

Every protected user-data request must follow this order:

1. Receive the bearer token.
2. Verify the JWT.
3. Extract and validate the user UUID.
4. Open a short transaction using `jobpilot_app`.
5. Establish transaction-local identity.
6. Read account state under the established identity context.
7. Reject pending-deletion or otherwise blocked accounts.
8. Perform authorised user-scoped operations.
9. Commit or roll back.
10. Close the transaction and session safely.

Transactions must not remain open during AI calls, external API requests, email operations or lengthy file processing.

### Transaction-local identity

The proposed implementation is:

`set_config('app.user_id', verified_user_id, true)`

This mechanism remains subject to U-09.

The implementation must:

- Set identity for every transaction touching user-owned tables.
- Never depend on a previous pooled connection's identity.
- Use parameterised SQL.
- Avoid arbitrary SQL execution.
- Fail closed when identity is missing or invalid.
- Use explicit user ownership filters in addition to RLS.

A custom PostgreSQL setting is not a cryptographically verified identity. A role able to execute arbitrary SQL may change its own setting. This mechanism protects against accidental missing filters within a trusted backend, not a compromised backend or SQL injection.

## 7. RLS and relational ownership

All user-owned tables must have RLS enabled.

`FORCE ROW LEVEL SECURITY` should be used where appropriate after evaluating ownership, migration and operational requirements.

Policies must:

- Fail closed when identity context is missing.
- Restrict reads to the current user.
- Restrict inserts to the current user.
- Prevent ownership changes.
- Restrict updates and deletes to the current user.

Use explicit `user_id` filters in application queries.

### Composite ownership

Where appropriate:

Parent table:

`UNIQUE (user_id, id)`

Child reference:

`FOREIGN KEY (user_id, parent_id)`

This prevents cross-user references between related records.

### Isolation tests

Test with the actual runtime role:

- SELECT isolation.
- INSERT ownership.
- UPDATE ownership.
- DELETE isolation.
- Forged user IDs.
- Cross-user foreign-key references.
- Missing identity.
- Invalid identity.
- Rollback.
- Connection-pool reuse.
- Concurrent requests.

## 8. Data API permissions

Keep the Data API enabled initially.

Before creating application tables, verify:

- Schema USAGE.
- Table privileges.
- Sequence privileges.
- Function execution privileges.
- PUBLIC privileges.
- Role inheritance.
- Default privileges.
- Future object permissions.

The private schema must remain unexposed.

Test actual Data API requests using the publishable key.

Do not assume RLS alone prevents access if a role has excessive privileges or bypass capabilities.

Avoid changing Supabase-managed platform grants.

## 9. Supabase Storage

Resume files must use private Supabase Storage.

The access mechanism remains unresolved.

Two options require comparison:

**Option A:** User-scoped Storage operations using the user's JWT.

**Option B:** A FastAPI-controlled file gateway with explicit ownership verification and narrowly scoped privileged operations if required.

Before uploads:

- Approve the access method.
- Verify bucket privacy.
- Implement user ownership authorization.
- Test cross-user download and deletion denial.
- Verify export and deletion behaviour.
- Validate file size, format and processing limits.

A user ID in an object path is not an authorization mechanism.

Do not assume PostgreSQL `auth.uid()` policies automatically apply to direct SQL operations from FastAPI.

## 10. User initialization

After successful Supabase Auth registration/login, an idempotent backend initialization operation should create required application-side records.

It must:

- Be safe to retry.
- Avoid overwriting existing preferences.
- Prevent cross-user initialization.
- Recover from partial failure.

A database trigger is not approved.

## 11. Account deletion

The approved direction is:

1. Mark account pending deletion.
2. Immediately block protected access, including existing valid JWT sessions.
3. Prevent continued application use during cleanup.
4. Clean up Storage and application data.
5. Record retryable cleanup progress.
6. Delete the Supabase Auth identity last.
7. Verify idempotency and cross-user safety.

Exact orchestration remains unresolved.

## 12. AI consent

External AI processing must remain disabled until informed consent is provided.

Before every external transmission:

- Check consent immediately before sending.
- Recheck consent for queued tasks.
- Block tasks when consent has been revoked.
- Send only necessary information.
- Exclude secrets and unnecessary personal information.
- Treat resume and job content as untrusted input.
- Verify generated claims against profile evidence.

Mock AI remains the default.

## 13. Browser security

Before protected dashboard implementation, approve:

- Browser session strategy.
- XSS mitigations.
- Content Security Policy.
- Token handling.
- Session refresh and logout behaviour.

The frontend must never receive database passwords or privileged Supabase credentials.

## 14. File processing

Resume processing must enforce:

- Upload size limits.
- File type validation.
- Processing timeouts.
- Memory and CPU limits.
- Maximum extracted-text size.
- DOCX decompression limits.
- Safe temporary-file cleanup.
- Rejection of malformed files.
- No execution of macros, scripts or embedded attachments.

TXT files require encoding and content validation rather than relying on magic bytes.

OCR remains deferred.

## 15. Acceptance criteria

Security Foundation completion requires:

1. Restricted runtime role verified.
2. Private schema and permissions verified.
3. RLS policies tested.
4. Composite ownership constraints tested.
5. JWT verification tested.
6. Transaction-local identity tested.
7. Connection-pool isolation tested.
8. Data API access restrictions verified.
9. Account deletion blocking tested.
10. Storage authorization tested before resume uploads.
11. AI consent controls tested before external AI integration.
12. All relevant automated security tests passing.

**Status:** Design proposal. No implementation or database changes are authorized by this document alone.

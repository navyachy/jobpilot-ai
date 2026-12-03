# JobPilot AI — Security Foundation Migration Plan

**Version:** 1.1
**Date:** 3 December 2026
**Status:** Proposed — awaiting owner approval
**Prerequisite:** Security Foundation Specification v1.1

## 1. Objective

Implement the approved security architecture incrementally using reviewed Supabase CLI SQL migrations and independently verified tests.

The plan separates database security, authentication, frontend sessions and Storage authorization.

No production user-data feature should be implemented until its required security gates pass.

## 2. Stage 0 — Pre-migration verification

Tasks:

- Confirm Supabase project configuration.
- Confirm exposed schemas.
- Confirm no application tables exist.
- Inspect JWT signing configuration.
- Verify migration connection behaviour.
- Establish backup and recovery procedure.
- Confirm GitHub repository synchronization.
- Review the proposed database ownership strategy.

Acceptance:

- Existing configuration documented.
- No unexpected application objects.
- Migration execution understood.
- No credentials committed.

## 3. Stage 1 — Finalize database role design

Resolve:

- Migration executor identity.
- Runtime role creation.
- Object ownership.
- Role memberships.
- Default privileges.
- Permission boundaries.

Approved runtime role:

`jobpilot_app`

Recommended but not yet approved:

`jobpilot_owner` NOLOGIN.

Before execution, demonstrate that the runtime role cannot:

- Bypass RLS.
- Own application tables.
- Assume privileged roles.
- Modify application schema definitions.
- Access unnecessary platform-managed objects.

Acceptance: a reviewed role design and executable SQL draft.

## 4. Stage 2 — Create the private schema

Proposed schema:

`jobpilot`

Tasks:

- Create schema.
- Establish ownership.
- Remove unnecessary PUBLIC permissions.
- Grant schema USAGE to runtime.
- Withhold CREATE from runtime.
- Configure default privileges.
- Keep schema outside Data API exposure.

Acceptance:

- Correct ownership.
- Correct schema permissions.
- No unintended Data API access.
- Future objects receive intended grants.

## 5. Stage 3 — Implement identity helper

Proposed helper:

`jobpilot.current_user_id()`

Proposed transaction-local identity:

`set_config('app.user_id', :user_id, true)`

Before implementation:

- Review the helper's SQL behaviour.
- Decide how invalid UUID values are handled.
- Review function ownership and execution grants.
- Avoid unnecessary SECURITY DEFINER usage.
- Review search-path safety.
- Verify identity cannot persist between transactions.

Acceptance:

- Missing identity fails closed.
- Valid identity resolves correctly.
- Invalid identity cannot authorize access.
- Transaction cleanup is verified.

## 6. Stage 4 — Database isolation proof

Create an initial security test table.

Proposed table:

`jobpilot.security_test_records`

Apply:

- RLS.
- Appropriate policies.
- User ownership constraints.
- Minimal runtime grants.

Test with two separate test users.

Required tests:

| Test | Expected outcome |
|---|---|
| Own-row SELECT | Allowed |
| Other-user SELECT | Denied |
| Other-user INSERT | Denied |
| Other-user UPDATE | Denied |
| Other-user DELETE | Denied |
| Forged user ID | Denied |
| Missing identity | Denied |
| Invalid identity | Denied |
| Cross-user reference | Denied |
| Reused connection | No identity leakage |

Use the actual `jobpilot_app` role.

Do not use `postgres` as evidence that runtime RLS works.

## 7. Stage 5 — Ownership constraints

Implement and test composite ownership constraints.

Requirements:

- Parent tables have suitable unique `(user_id, id)` keys.
- Child references use `(user_id, parent_id)` where applicable.
- Cross-user references are rejected.
- Optional relationship NULL behaviour is verified.

Production relationships will be designed separately with the application schema.

## 8. Stage 6 — FastAPI database integration

Tasks:

- Add SQLAlchemy connection configuration.
- Use psycopg.
- Configure transaction-scoped sessions.
- Set verified identity for each user-data transaction.
- Implement commit/rollback handling.
- Ensure pooled connections are cleaned up.
- Add concurrency tests.

Keep transactions short.

Do not hold database transactions open during AI processing or external network requests.

Acceptance:

- FastAPI uses only restricted runtime credentials.
- Transactions are properly scoped.
- Rollbacks work.
- Concurrent users remain isolated.

## 9. Stage 7 — JWT verification

Inspect the active Supabase signing configuration first.

Implement:

- Signature verification.
- Algorithm allowlist.
- Issuer validation.
- Audience validation.
- Expiry validation.
- Subject UUID validation.
- Expected role-claim validation.

Tests:

- Valid token.
- Expired token.
- Invalid signature.
- Wrong issuer.
- Wrong audience.
- Invalid subject.
- Unexpected role.

No key rotation during inspection.

## 10. Stage 8 — Account initialization and deletion protection

Tasks:

- Design initial profile/settings records.
- Implement idempotent backend initialization.
- Add pending-deletion state.
- Block access for existing valid sessions.
- Ensure cleanup is retryable.
- Delete Auth identity last.

Acceptance:

- Initialization can be retried safely.
- Existing preferences are preserved.
- Pending-deletion users are blocked.
- Other users remain unaffected.

## 11. Stage 9 — Data API verification

Verify:

- `jobpilot` is not exposed.
- API roles lack application-table access.
- PUBLIC privileges are appropriate.
- Schema and object permissions are correct.
- Sequence permissions are correct.
- Function execution permissions are correct.
- Default privileges are safe.
- Actual publishable-key requests cannot access private application records.

Avoid indiscriminate modifications to Supabase-managed grants.

## 12. Stage 10 — Frontend authentication security

Before protected dashboard work:

- Approve session strategy.
- Approve token handling.
- Approve refresh/logout behaviour.
- Define CSP.
- Define XSS mitigations.
- Test unauthorized and expired sessions.

Public landing pages can remain independent of this gate.

## 13. Stage 11 — Private Storage foundation

Resolve U-10 before implementation.

Compare:

- User-JWT Storage access.
- Backend-mediated Storage access.

Then:

- Create private bucket.
- Configure authorization.
- Test upload and download.
- Test cross-user denial.
- Test deletion and export.
- Apply file-processing constraints.

No production resume uploads before passing these tests.

## 14. Stage 12 — AI consent foundation

Before connecting a live AI provider:

- Implement informed consent.
- Implement revocation.
- Recheck consent immediately before transmission.
- Block queued tasks after revocation.
- Enforce the pause-automation control.
- Test prompt-injection boundaries.
- Verify evidence-grounded output.

Mock AI remains the default until a live provider passes the separate privacy, retention, pricing and commercial-use review.

## 15. Proposed migration files

The following filenames are provisional and must be reconciled with the approved migration ownership strategy.

| File | Purpose |
|---|---|
| `0001_security_roles.sql` | Dedicated role foundation |
| `0002_private_schema.sql` | Private schema and permissions |
| `0003_rls_helpers.sql` | Identity helper functions |
| `0004_security_test_table.sql` | Isolation test table |
| `0005_security_test_policies.sql` | Test RLS policies |
| `0006_ownership_constraints.sql` | Composite ownership constraints |
| `0007_application_foundation.sql` | Initial application tables |
| `0008_application_rls.sql` | Application RLS policies |
| `0009_default_privileges.sql` | Permission and default-privilege verification |

Storage policies should be handled separately after U-10 is resolved.

Do not create all migrations in advance. Each should be reviewed in sequence.

## 16. Rollback and recovery

Before every migration:

- Review affected objects.
- Confirm backup availability.
- Understand dependencies.
- Define recovery steps.

After a failed migration:

1. Stop subsequent execution.
2. Inspect the actual database state.
3. Determine whether changes were atomic.
4. Review partial changes.
5. Prepare a corrected migration or recovery procedure.
6. Execute only after approval.

Never blindly rerun failed SQL.

### 16.1 Migration 0001 — Security roles and private schema rollback

**Purpose:** Restore the database to its pre-Migration-0001 state if the migration must be reversed.

**Important:** This procedure is intended for a controlled rollback in a disposable or explicitly approved environment. It must not be executed against hosted Supabase without separate approval.

**Preconditions:**
- Confirm Migration 0001 is the only migration that created or modified the affected objects.
- Confirm no application tables, functions, or other objects depend on the JobPilot roles or schema.
- Confirm no subsequent migration depends on these objects.
- Take a backup where appropriate.
- Stop application processes using the affected roles.

**Step 1 — Restore default function privileges**

Execute as a sufficiently privileged migration administrator:

```sql
SET ROLE jobpilot_owner;

ALTER DEFAULT PRIVILEGES
GRANT EXECUTE ON FUNCTIONS TO PUBLIC;

SET ROLE postgres;
```

**Step 2 — Remove private schema**

```sql
SET ROLE jobpilot_owner;

REVOKE ALL ON SCHEMA jobpilot
FROM PUBLIC, anon, authenticated, service_role, jobpilot_app;

DROP SCHEMA jobpilot RESTRICT;

SET ROLE postgres;
```

`RESTRICT` intentionally prevents deletion if dependent objects remain.

**Step 3 — Verify default privileges**

Before dropping the owner role, verify that no default-privilege records remain for it:

```sql
SELECT *
FROM pg_default_acl
WHERE defaclrole = 'jobpilot_owner'::regrole;
```

Expected: zero rows.

If records remain, stop and investigate. Do not force role deletion.

**Step 4 — Drop restricted roles**

Only after confirming that no dependencies remain:

```sql
DROP ROLE jobpilot_app;
DROP ROLE jobpilot_owner;
```

**Step 5 — Verify restoration**

```sql
SELECT rolname
FROM pg_roles
WHERE rolname IN ('jobpilot_owner', 'jobpilot_app');

SELECT schema_name
FROM information_schema.schemata
WHERE schema_name = 'jobpilot';
```

Both queries must return zero rows.

Also verify that the original default privilege configuration has been restored.

**Rollback limitations:**
- This procedure assumes Migration 0001 is the sole source of the affected changes.
- It must not remove objects created by later migrations.
- It does not reverse unrelated database changes.
- If any step fails, stop, inspect the database and prepare a revised recovery procedure.
- Never use `DROP SCHEMA ... CASCADE` as a shortcut.

## 17. Completion criteria

Security Foundation is complete only when:

- Runtime role is correctly restricted.
- Private schema is correctly configured.
- RLS and ownership constraints pass tests.
- JWT validation works.
- Transaction-local identity is safe under connection pooling.
- Data API cannot access private application records.
- Account deletion blocks existing sessions.
- Storage authorization is tested.
- AI consent controls are tested before external AI integration.
- All required security tests pass.

## 18. Decision dependencies

| Decision | Dependency |
|---|---|
| U-01 Connection mode | Hosting network and SQLAlchemy behaviour |
| U-02 JWT configuration | Actual Supabase signing configuration |
| U-04 Elevated credentials | Specific privileged operation |
| U-05 Browser session/CSP | Before authenticated dashboard |
| U-09 Identity mechanism | Before RLS helper migration |
| U-10 Storage access | Before resume uploads |
| U-11 Deletion workflow | Before account deletion feature |
| U-12 Local versus remote development | Before local environment setup |
| R-01 Security automation | Recommended for CI verification |

**Project status:** Milestone 1 is complete. Security Foundation implementation has not started.

**Next action:** Approve the design, resolve the migration execution strategy, and prepare the first SQL migration for independent review. No database changes should occur before explicit approval.

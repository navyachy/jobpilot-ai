# JobPilot AI — Implementation Plan

**Status:** Milestone 1 complete; security foundation pending.
**Last updated:** 3 December 2026

## 1. Execution rules

- Work in small, reviewable milestones.
- Do not implement product features ahead of their security gates.
- Keep approved decisions in `DECISIONS.md`.
- Use Supabase CLI SQL migrations as the only schema migration source.
- Do not let AI coding tools make product/security decisions without owner approval.
- Never claim tests passed unless they were actually run and results recorded.
- Keep secrets out of chat, source control, screenshots, and logs.

## 2. Completed: Foundation — Application Skeleton

### Backend
- FastAPI entry point.
- CORS settings loaded from configuration.
- `GET /health`.
- Basic health test.

### Frontend
- Next.js + TypeScript skeleton.
- API base URL configuration.
- Health request to backend.

### Verification checkpoint
- Backend test: one passed.
- Frontend production build: passed.
- Type check: passed.
- Live frontend-to-backend health request: verified.
- Commit `cd39f4b` pushed to `main`.

This milestone did not create database tables, migrations, authentication, RLS, or product features.

## 3. Next: Security Foundation — Authentication and Multi-User Isolation

### SF-A — Read-only Supabase inspection
No configuration changes.
1. Inspect JWT signing configuration and record algorithm/key type without exposing secrets.
2. Inspect connection modes, IPv4/IPv6 requirements, and pooler options.
3. Inspect Data API exposure and current grants/default privileges.
4. Inspect relevant Auth settings, including email confirmation and rate limits.
5. Record findings and unresolved risks.

**Gate:** No key rotation, grant changes, role creation, or schema changes during this inspection.

### SF-B — Security design approval
Prepare and review:
- JWT verification strategy based on the actual signing setup;
- database connection mode;
- restricted `jobpilot_app` role and grants;
- transaction-local identity mechanism and its limitations;
- RLS policies and fail-closed behaviour;
- composite ownership constraints;
- Data API grant strategy, including `PUBLIC` and default privileges;
- initial user-record creation flow;
- account-state and pending-deletion checks;
- Storage access approach;
- browser session strategy and CSP prerequisites.

Initial user records should be created through an idempotent backend initialization flow after authentication, not an unreviewed trigger.

**Gate:** Owner approves the design before migrations or permission changes.

### SF-C — Database baseline and isolation tests
1. Create reviewed SQL migrations.
2. Create role/schema/table foundations with migration credentials.
3. Create the restricted runtime role and verify inherited attributes.
4. Add initial user-owned tables only as justified by the first vertical slice.
5. Add RLS policies and composite ownership constraints.
6. Audit Data API grants and default privileges.
7. Write database-level tests using the actual runtime role.

Tests must include SELECT, INSERT, UPDATE, DELETE, forged `user_id`, cross-user foreign keys, missing identity, pooled-connection identity leakage, and privilege boundaries.

Database tests may set transaction-local identity directly in test SQL as the restricted role; they do not need to wait for JWT implementation.

**Gate:** Database isolation tests pass before product data features.

### SF-D — FastAPI JWT and database transaction integration
1. Implement JWT validation based on inspected configuration.
2. Validate signature, configured algorithm, issuer, audience, expiry, subject, and authenticated role.
3. Create a request-scoped database session/transaction pattern.
4. Establish transaction-local identity from verified `sub`.
5. Check account state after identity is established.
6. Use explicit `user_id` filters.
7. Ensure transaction commit/rollback and connection cleanup.
8. Test invalid tokens, missing identity, pending deletion, and isolation.

Do not hold DB transactions open during external calls or long processing.

### SF-E — Frontend authentication and session
Before protected dashboard implementation, settle session storage, refresh behaviour, XSS mitigation, and CSP. Implement sign-up, login, logout, reset flow, and bearer-token API calls using Supabase Auth.

The public landing page can proceed independently, but protected dashboard/session handling cannot bypass this gate.

### SF-F — End-to-end isolation
Use at least two independent test users. Verify that user A cannot access or alter user B's profile, jobs, applications, files, or settings. Test both UI and direct API requests. Confirm Data API cannot expose private application tables.

**Gate:** Owner reviews test evidence before resume/profile product features.

## 4. Product Development — First Usable Vertical Slice

After SF-A through SF-F:
1. Idempotent profile/settings initialisation.
2. Basic profile and preferences.
3. Manual job entry and duplicate flagging.
4. Deterministic hard filters.
5. Job save/reject workflow.
6. Separate application records and status tracking.
7. Append-only activity events as operations are added.

## 5. Resume and verified profile

Before uploads:
- approve private Storage access;
- test user ownership and cross-user denial;
- implement file validation and resource limits;
- implement safe parsing and temporary-file cleanup;
- implement review/correction before extracted facts become verified.

Support up to three active resume versions. OCR remains deferred.

## 6. AI-assisted features

Mock AI first. Before the first AI task:
- implement consent default-off;
- check consent immediately before provider transmission;
- block queued work after consent revocation;
- implement server-side pause control;
- treat user-supplied documents/job descriptions as untrusted input;
- validate factual claims against profile evidence;
- log action metadata without storing secrets or unnecessary PII.

Live provider selection requires separate comparison of quality, pricing, retention, privacy, and commercial terms.

## 7. Deferred integrations

- Phase 2: permitted ATS/company-board and job API integrations after terms and access review.
- Phase 3: Gmail read-only integration.
- No automatic application submission or unapproved message sending.

## 8. Definition of done

A task is done only when:
- implementation matches approved decisions;
- relevant tests are added and run;
- security and failure cases are considered;
- no secrets are committed;
- documentation is updated;
- actual results are reported without exaggeration.

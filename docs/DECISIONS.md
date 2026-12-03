# JobPilot AI — Decision Register

**Last updated:** 3 December 2026
**Purpose:** This is the authoritative record of project decisions. An AI assistant or implementer may recommend a decision, but only the project owner approves it.

## 1. Status definitions

- **Approved:** Explicitly accepted by the project owner. Implement consistently unless the owner changes it.
- **Direction approved:** The design direction is accepted, but implementation details, tests, or operational choices still require review.
- **Unresolved:** No final decision. Do not silently choose an option with material security, cost, or product consequences.
- **Recommendation:** A proposed improvement, not an approved requirement.

## 2. Project state

- JobPilot AI is a multi-user job-search workspace, not a one-person script.
- The private GitHub repository is `navyachy/jobpilot-ai`.
- The Supabase project exists.
- Milestone 1 application skeleton is implemented, tested, committed, and pushed.
- No application database tables or SQL migrations exist.
- Supabase Auth is not integrated into the app.
- No product features beyond the skeleton health-check integration are implemented.
- Security controls described as future requirements must not be represented as already active.

## 3. Approved decisions

| ID | Decision |
|---|---|
| A-01 | Build a modular monolith, not microservices. |
| A-02 | Use a monorepo with `/frontend`, `/backend`, `/docs`, and `/supabase`. |
| A-03 | Frontend: Next.js + TypeScript. |
| A-04 | Backend: Python + FastAPI. |
| A-05 | Supabase PostgreSQL is the application database. |
| A-06 | Supabase Auth owns registration, login, sessions, and password reset. |
| A-07 | FastAPI uses SQLAlchemy + psycopg as its primary PostgreSQL access layer. |
| A-08 | Supabase CLI SQL migrations are the sole schema migration source of truth; do not add Alembic as a competing migration system. |
| A-09 | Browser-to-FastAPI requests use `Authorization: Bearer <Supabase access token>`. |
| A-10 | FastAPI validates Supabase JWT signature and required claims before trusting the user identity. |
| A-11 | Mock AI is the initial/default provider. A live AI provider has not been selected. |
| A-12 | MVP job discovery is manual entry only. |
| A-13 | The MVP must support multiple users with strict user-data separation. |
| A-14 | Resume files are intended to use private Supabase Storage; the precise access mechanism remains unresolved. |

## 4. Approved security design directions

These directions are approved, but are not yet implemented or proven:

| ID | Direction |
|---|---|
| DA-01 | Separate privileged migration access from the restricted runtime database role. |
| DA-02 | FastAPI user requests must use a dedicated `jobpilot_app` PostgreSQL login role that is not a superuser, not a table owner, and does not have `BYPASSRLS`, directly or through inherited roles. |
| DA-03 | Verify the user's JWT before opening a user-data transaction. Establish the verified identity transaction-locally for every transaction that touches user-owned tables. |
| DA-04 | Use explicit `user_id` filters in application queries in addition to database Row Level Security (RLS). RLS policies must fail closed if identity context is absent. |
| DA-05 | Enable and force RLS where appropriate on user-owned tables. Test the actual runtime role and connection path. |
| DA-06 | Enforce ownership in relational references: parent rows should have a unique `(user_id, id)` key and child references should use a matching composite foreign key `(user_id, parent_id)`. |
| DA-07 | Database-level isolation tests must cover reads, inserts, updates, deletes, forged ownership, and cross-user references. |
| DA-08 | Keep Supabase Data API enabled initially, but audit and remove unnecessary access for `anon`, `authenticated`, `PUBLIC`, and inherited roles. The browser must not directly access private application tables. |
| DA-09 | Do not load a general service-role/secret key into the ordinary application runtime. Introduce elevated credentials only for a specific, reviewed operation that requires them. |
| DA-10 | Inspect current JWT signing configuration before changing algorithms or rotating keys. Do not rotate keys as part of inspection. |
| DA-11 | Account deletion begins by marking the account pending deletion and blocking access; cleanup must be retryable and idempotent, with Auth deletion last. |
| DA-12 | External AI processing is disabled until the user gives informed consent. Consent must be rechecked immediately before transmission, including for queued tasks. |
| DA-13 | Complete and test database/authentication isolation before building user-data product features. |

### Important limitation of transaction-local identity

A PostgreSQL custom setting such as `app.user_id`, set with `SET LOCAL` or `set_config(..., true)`, is not a cryptographically authenticated identity. A database role that can execute arbitrary SQL may be able to change its own setting. This design is intended to reduce accidental cross-user access and missing-filter mistakes inside a trusted FastAPI service. It does **not** protect against a fully compromised backend or arbitrary SQL execution.

Therefore:
- use parameterised SQL and safe ORM query construction;
- never execute untrusted SQL;
- restrict database privileges;
- treat SQL injection as a critical vulnerability;
- use explicit ownership filters;
- test fail-closed behaviour and transaction cleanup.

## 5. Unresolved decisions

| ID | Question |
|---|---|
| U-01 | Which Supabase PostgreSQL connection mode should the backend use: direct, session pooler, or transaction pooler? Decide after inspecting deployment network support and SQLAlchemy connection behaviour. |
| U-02 | What JWT signing algorithm/key configuration is currently active, and what verification implementation is appropriate? Inspect first. |
| U-03 | Is a migration to asymmetric signing needed? No rotation until a migration plan and impact analysis are approved. |
| U-04 | Which narrowly scoped elevated operations, if any, require privileged credentials? |
| U-05 | What browser session strategy and Content Security Policy will be used? This must be decided before protected dashboard/session implementation. |
| U-06 | What email provider/configuration and authentication email templates/rate limits will be used? |
| U-07 | Which live AI provider, if any, passes quality, privacy, retention, pricing, and commercial-use review? |
| U-08 | How will local and production frontend/backend runtimes be hosted? |
| U-09 | What exact PostgreSQL identity-context mechanism and helper functions will be used? |
| U-10 | How will FastAPI securely access private resume Storage objects? |
| U-11 | What exact deletion workflow will remove Storage objects, database data, and Auth identity? |
| U-12 | Will local Supabase development be used, or will early work use the remote development project? Docker is only required if local Supabase is selected. |
| U-13 | How should older roadmap milestone numbers be reconciled with the descriptive milestone names in the implementation plan? Owner approval is required before renumbering. |
| U-14 | What database health checks and monitoring are required beyond the existing API `/health` endpoint? |
| U-15 | Which permitted job-source integrations should be prioritised for Phase 2? |
| U-16 | Which hosting providers and deployment regions satisfy cost, privacy, and operational requirements? |

## 6. Recommendations — not yet approved

- **R-01:** Add automated checks that verify the runtime role's attributes, table ownership, RLS state, grants, and default privileges.
- **R-02:** Make activity events append-only; corrections and retries should create new events rather than rewriting history.
- **R-03:** Use PostgreSQL `JSONB` for genuinely flexible structured metadata, not as a substitute for relational constraints.
- **R-04:** Configure default privileges so future tables do not accidentally become accessible through the Data API.
- **R-05:** Create user-owned initial records through an idempotent backend initialization flow after successful authentication, rather than adding an unreviewed database trigger.

## 7. Change control

When a decision changes:
1. Record the old decision and reason for change.
2. Update this register first.
3. Update every affected architecture, security, scope, implementation, and roadmap document.
4. Identify required migrations and compatibility impacts.
5. Do not claim the new design is implemented until tests verify it.

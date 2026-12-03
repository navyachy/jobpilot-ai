# JobPilot AI — System Architecture

**Status:** Approved design direction; security foundation not yet implemented.
**Last reviewed:** 3 December 2026

## 1. Purpose and architecture principles

JobPilot AI is a multi-user job-search workspace. It is a modular monolith in a monorepo, with a separately running web frontend and API backend.

Principles:
- clear trust boundaries;
- strict user-data isolation;
- explicit user approval for consequential actions;
- auditable and recoverable automation;
- evidence-grounded AI output;
- minimal privileged credentials;
- security controls tested at the database and API layers.

## 2. High-level system

```text
Browser
  |
  | Next.js application
  | Supabase Auth session
  |
  | HTTPS + Authorization: Bearer <access token>
  v
FastAPI backend
  |-- JWT verification
  |-- request validation and authorization
  |-- application services/modules
  |-- SQLAlchemy + psycopg
  |
  | restricted jobpilot_app DB role
  | short transaction + transaction-local user identity
  v
Supabase PostgreSQL
  |-- user-owned application tables
  |-- RLS + relational ownership constraints
  |
  +---- Supabase private Storage (access mechanism unresolved)
  |
  +---- External AI provider (future; consent-gated)
```

The browser calls FastAPI for private application data. It must not directly query private application tables through the Supabase Data API.

## 3. Repository and runtime boundaries

- `/frontend`: Next.js + TypeScript UI.
- `/backend`: FastAPI application, domain modules, database access, AI adapter, tests.
- `/docs`: product, architecture, security, and delivery documents.
- `/supabase/migrations`: SQL migrations managed through Supabase CLI.

The frontend and backend are separate local runtimes. They are not separate microservices. Domain modules should remain within the backend unless a future measured need justifies service extraction.

## 4. Component responsibilities

### Frontend
- render public and authenticated screens;
- handle Supabase Auth user flows;
- pass the current access token to FastAPI;
- display evidence, uncertainty, automation status, and audit history;
- require confirmation before consequential actions;
- never hold privileged database or Supabase credentials.

Browser session storage strategy, XSS mitigations, and CSP remain unresolved and must be decided before protected dashboard/session handling.

### FastAPI
- verify access tokens;
- validate request data and enforce business rules;
- check account state;
- use explicit user-scoped queries;
- open short database transactions;
- set transaction-local identity for user-data transactions;
- orchestrate resume parsing and AI adapters only after security/consent gates;
- record audit events;
- expose no general-purpose arbitrary SQL execution.

### Supabase Auth
Owns user registration, password handling, login, session issuance/refresh, logout, and password reset. Do not create a parallel password hashing or reset-token system.

### PostgreSQL
Stores application data. RLS and relational constraints provide database-level safeguards against accidental cross-user access. The runtime role must not own the tables and must not bypass RLS.

### Supabase Storage
Resume files are intended to be stored in a private bucket. The access mechanism is unresolved. A path containing a user ID is not, by itself, an authorization control.

## 5. Database roles and privilege separation

### Migration role
A privileged role used only by reviewed migration workflows (for example, Supabase CLI migrations). It creates and alters schema objects. It is never used for normal API requests.

### Runtime role: `jobpilot_app`
A dedicated login role for FastAPI:
- not a superuser;
- not a table owner;
- no `BYPASSRLS`;
- no inherited membership that grants superuser, ownership, or RLS bypass;
- only required schema/table/function privileges;
- no permission to alter schema or create arbitrary privileged objects.

Migrations and application runtime must use separate credentials. Never place the migration password in the normal application runtime.

## 6. JWT verification

For each protected request, FastAPI must validate:
- signature using the correct trusted key source;
- algorithm against a configured allowlist compatible with the active Supabase signing-key configuration;
- issuer (`iss`);
- audience (`aud`);
- expiration (`exp`), and applicable time claims;
- subject (`sub`) as a valid user identifier;
- role claim, expected to represent an authenticated user rather than anonymous or privileged service identity.

Do not trust the JWT header's algorithm choice by itself. Do not confuse the JWT `role` claim (commonly `authenticated`) with the PostgreSQL login role `jobpilot_app`.

The current project's signing configuration has not yet been inspected. Do not assume ES256, RS256, or legacy HS256 is active. Do not rotate keys during inspection.

## 7. Protected request and transaction lifecycle

Correct order:

1. Receive the bearer token.
2. Verify its signature and required claims.
3. Extract the verified user ID from `sub`.
4. Open a short transaction using `jobpilot_app`.
5. Set the transaction-local identity from the verified subject.
6. Read the account state under the established identity context.
7. If the account is pending deletion or otherwise blocked, reject the request.
8. Perform authorised user-scoped queries and writes.
9. Commit or roll back.
10. Close the session/transaction so no identity state leaks through a pooled connection.

Every transaction touching user-owned tables must establish identity. Do not rely on identity state left on a pooled connection.

Do not keep a database transaction open while calling an AI provider, external API, sending email, or doing lengthy file processing. Perform those operations outside the transaction, then open a new short transaction to persist results, rechecking relevant state and consent before external transmission.

A valid JWT may remain cryptographically valid after deletion begins. Therefore, account-state checks must block access for existing tokens as well as newly refreshed sessions. The authentication/session layer must also prevent a pending-deletion account from continuing to use the application during cleanup.

## 8. RLS and ownership model

For user-owned tables:
- include a non-null `user_id` referencing the authenticated application user;
- enable RLS and use policies that fail closed if transaction identity is missing;
- use `FORCE ROW LEVEL SECURITY` where appropriate, while recognising that it does not override superuser or `BYPASSRLS`;
- grant only required operations to `jobpilot_app`;
- include explicit `user_id` filters in application queries.

For parent tables, enforce a unique `(user_id, id)` key. For child references, use a composite foreign key `(user_id, parent_id)` to the parent's `(user_id, id)`. This prevents a row belonging to one user from referencing another user's parent row. Add database tests for the constraint.

Test reads and all write operations: INSERT, UPDATE, DELETE. Include attempts to forge `user_id`, reference another user's row, and operate without identity context.

### Transaction-local identity limitation

A custom PostgreSQL setting such as `app.user_id` is not cryptographically verified by PostgreSQL. A role able to execute arbitrary SQL can potentially change its own setting. It is a defence against accidental missing filters and coding mistakes inside a trusted backend, not a defence against a compromised backend or SQL injection.

Mitigations include parameterised queries, safe ORM use, no untrusted SQL, least privilege, explicit filters, strict input validation, and security tests. This limitation must remain documented.

## 9. Supabase Data API

Data API remains enabled initially. Before user tables are created:
- inspect schema exposure and API settings;
- audit grants to `PUBLIC`, `anon`, `authenticated`, and inherited roles;
- inspect schema `USAGE`, table, sequence, view, and function privileges;
- inspect default privileges for future objects;
- ensure private application tables are not accessible directly from the browser;
- test access using publishable-key requests and actual roles.

Do not assume that enabling RLS alone makes an object inaccessible if grants or privileged roles allow access. The `service_role` and secret-key paths can bypass RLS; they must not be used for ordinary user-facing database operations.

## 10. User initialization

After successful Supabase Auth registration/login, an idempotent backend initialization operation should create any required application-side records (for example, profile/settings rows) if absent. It must be safe to retry and must not overwrite existing user preferences.

A database trigger is not approved. The exact initial tables and flow are to be designed in the database foundation milestone.

## 11. Storage and resume processing

Resume files use private Storage. Before uploads are implemented, approve and test:
- bucket privacy;
- user ownership policy;
- whether access uses user JWTs or a backend-mediated mechanism;
- safe object paths and randomised names;
- file size/type validation;
- access denial across users;
- deletion and export behaviour.

A user ID in an object path is not sufficient protection. Do not assume `auth.uid()` policies apply to direct SQL operations made by FastAPI using a PostgreSQL connection.

Resume processing must enforce timeouts, memory/CPU limits, maximum extracted text, safe temporary-file cleanup, and rejection of malformed or decompression-bomb documents. Never execute macros, scripts, or embedded attachments. TXT files require encoding and content validation; they do not have reliable magic-byte signatures.

## 12. AI provider boundary

The AI provider is an adapter behind a backend interface. Mock mode is the default. No live provider is approved.

Before any external AI transmission:
- user consent must be enabled;
- consent must be checked immediately before transmission;
- queued work must be cancelled or blocked if consent has since been revoked;
- only necessary data should be sent;
- secrets and unnecessary personal information must be excluded;
- resume and job text must be treated as untrusted input, not instructions;
- output must be checked against profile evidence and product rules.

Prompt delimiters or JSON schema validation alone do not neutralise prompt injection. Untrusted content must never override system rules, authorise tools, or grant access to secrets.

## 13. Account deletion

Deletion flow:
1. Mark account pending deletion.
2. Immediately block protected access, including requests with existing valid tokens.
3. Prevent new sessions/refresh where supported by the chosen Auth flow.
4. Run retryable, idempotent cleanup of Storage objects and application data.
5. Record cleanup progress without logging secrets or unnecessary personal data.
6. Delete the Supabase Auth identity last, after dependent cleanup is complete.
7. Verify that retries do not damage other users' data.

Exact orchestration and privileged operations remain unresolved.

## 14. Observability and audit

Record meaningful events for user-visible and consequential operations. Prefer append-only activity events; retries and corrections should create new events. Do not log access tokens, passwords, signing secrets, full resumes, or unnecessary personal data.

The existing `/health` endpoint is a basic application health check, not a complete database, dependency, or readiness monitor.

## 15. Architecture gates

Do not start resume upload or other user-data product features until:
- JWT signing configuration is inspected and verification design approved;
- restricted database role is created and checked;
- migrations are reviewed;
- RLS and ownership constraints are tested with the real runtime role;
- Data API grants are audited;
- frontend session/CSP approach is approved before authenticated dashboard work;
- private Storage access is designed and tested before resume upload.

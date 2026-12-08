# JobPilot AI — Decision Register

**Last updated:** 5 December 2026
**Purpose:** Authoritative record of project decisions. An AI assistant or implementer may recommend a decision; only the project owner approves it.

## 1. Status definitions

- **Approved:** Explicitly accepted by the project owner. Implement consistently unless the owner changes it.
- **Direction approved:** Design direction accepted; implementation details still require review.
- **Unresolved:** No final decision. Do not silently choose an option with material security, cost, or product consequences.
- **Recommendation:** Proposed improvement, not an approved requirement.

## 2. Project state (5 December 2026)

- Multi-user job-search workspace. Private repository: `navyachy/jobpilot-ai`.
- Supabase project `jobpilot-ai` (ref `zrgphwixyetahmvmacem`, Mumbai, free plan) serves as the development database until launch (A-18).
- Milestone 1 application skeleton: implemented and verified.
- Migration 0001 (roles, private schema): applied and verified 3 Dec 2026.
- Migration 0002 (first-slice tables, RLS, runtime login): applied 5 Dec 2026; verified by 11 automated database isolation tests run as `jobpilot_app` through the session pooler.
- JWT signing inspected: ES256 via JWKS.
- Not yet implemented: FastAPI JWT verification, frontend Supabase Auth, product features.

## 3. Approved decisions

| ID | Decision |
|---|---|
| A-01 | Modular monolith, not microservices. |
| A-02 | Monorepo with `/frontend`, `/backend`, `/docs`, `/supabase`. |
| A-03 | Frontend: Next.js + TypeScript. |
| A-04 | Backend: Python + FastAPI. |
| A-05 | Supabase PostgreSQL is the application database. |
| A-06 | Supabase Auth owns registration, login, sessions, and password reset. |
| A-07 | FastAPI uses SQLAlchemy + **pg8000** (pure-Python driver). Changed 5 Dec 2026 from psycopg; see §7. |
| A-08 | Supabase CLI SQL migrations are the sole schema migration source of truth; no Alembic. Push with `npx supabase db push --remote`. |
| A-09 | Browser-to-FastAPI requests use `Authorization: Bearer <Supabase access token>`. |
| A-10 | FastAPI validates the Supabase JWT signature and required claims before trusting identity. |
| A-11 | Mock AI is the initial/default provider. No live provider selected. |
| A-12 | **Job discovery (changed 7 Dec 2026):** automatic discovery from licensed APIs only (Adzuna, Jooble, and public company career-board APIs such as Greenhouse, Lever and Ashby), plus manual entry. No scraping of LinkedIn, Naukri, Indeed or any other site. |
| A-13 | The MVP supports multiple users with strict user-data separation. |
| A-14 | Resume files use private Supabase Storage; access mechanism unresolved (U-10). |
| A-15 | **Identity mechanism (resolves U-09):** after JWT verification, FastAPI calls `set_config('app.user_id', <verified sub>, true)` at the start of every user-data transaction (`user_transaction()` in `backend/app/db/session.py`). RLS policies compare `user_id` with `jobpilot.current_user_id()`, which returns NULL when unset, so access fails closed. **The Stage 3 HMAC identity helper is closed and will not be built**: it defended against a compromised backend, which §5 explicitly accepts as out of scope for this layer. Tasks T-1, T-3 and Test 33C are closed. |
| A-16 | **Connection mode (resolves U-01):** the backend connects as `jobpilot_app` through the Supabase **session pooler**, with TLS verified against Supabase's CA certificate (`backend/certs/`). |
| A-17 | **Browser sessions (resolves U-05):** Next.js uses `@supabase/ssr` cookie-based sessions with standard security headers. A strict Content Security Policy is finalised before public launch. |
| A-18 | **Environments (resolves U-12):** no Docker or local Supabase. `jobpilot-ai` is the development database until launch; a separate production project is created at launch. Destructive changes always require owner confirmation. |
| A-19 | **JWT verification (resolves U-02, U-03):** the project uses asymmetric **ES256** signing keys. FastAPI verifies tokens against the project JWKS (`/auth/v1/.well-known/jwks.json`) with an algorithm allowlist of `ES256` only, and checks `iss`, `aud = authenticated`, `exp`, `sub`, and `role = authenticated`. No JWT secret is stored in the backend. No key migration is needed. |
| A-20 | **Process:** only `DECISIONS.md`, `README.md` and `DEVELOPMENT_ROADMAP.md` are maintained. Other documents in `/docs` are historical reference. Security properties are verified by automated tests rather than manual inspection rounds or evidence packs. Milestones use descriptive names, not numbers (resolves U-13). |
| A-21 | **Hidden-job features:** a target company watchlist (career boards checked daily) and referral/outreach drafts. The user always sends messages; email addresses are never guessed. |
| A-22 | **₹0 beta stack for 3–4 testers:** Supabase free, Vercel free, Render free (sleeps when idle), Gemini free tier. Move to a paid AI tier before public launch. |
| A-23 | **AI provider for the beta (resolves U-07):** Gemini behind one adapter (`backend/app/ai/provider.py`); main model `gemini-3.5-flash-lite`, fallback `gemini-3.1-flash-lite`, automatic retries when busy. The mock provider is the default and is always used in tests. Only redacted text (no name, email, phone or links) is sent. Suggestions are checked against the resume and unsupported facts removed. |
| A-24 | **Resumes stored as text only (resolves U-10):** uploaded files are read in memory and discarded; up to 3 versions per user. The confirmed profile is one JSON document whose items carry IDs for evidence references (a deliberate exception to R-03). |
| A-25 | **Product promise:** faster, stronger applications and earlier access to openings. Never guaranteed interviews or offers. |

## 4. Security design directions

| ID | Direction | Status |
|---|---|---|
| DA-01 | Separate migration access from the restricted runtime role. | Implemented and verified |
| DA-02 | Runtime role `jobpilot_app`: not superuser, not table owner, no `BYPASSRLS`. | Implemented and verified (test) |
| DA-03 | Verify the JWT before opening a user-data transaction; set identity transaction-locally per transaction. | DB side verified; JWT side pending |
| DA-04 | Explicit `user_id` filters in application queries plus fail-closed RLS. | RLS verified; app queries pending |
| DA-05 | RLS enabled and forced on user-owned tables, tested with the real runtime role. | Implemented and verified |
| DA-06 | Composite `(user_id, id)` ownership keys and foreign keys. | Implemented and verified |
| DA-07 | Isolation tests cover reads, writes, forged ownership, and cross-user references. | Implemented and verified |
| DA-08 | Browser must not access private tables via the Data API. | Verified: `jobpilot` schema not exposed; API roles have no schema or table privileges (test) |
| DA-09 | No service-role/secret key in the ordinary runtime. | Enforced; removed from `.env.example` |
| DA-10 | Inspect JWT signing before any key changes. | Done (A-19) |
| DA-11 | Account deletion: mark pending, block access, idempotent cleanup, Auth identity deleted last. | Pending |
| DA-12 | External AI requires informed consent, rechecked before transmission. | Pending |
| DA-13 | Database and authentication isolation tested before user-data features. | DB done; auth pending |

### Accepted limitation of transaction-local identity

`app.user_id` is not cryptographically authenticated. A role able to run arbitrary SQL could change it. This layer protects against missing filters and coding mistakes inside a trusted backend, not against a compromised backend or SQL injection. Therefore: parameterised queries only, no untrusted SQL, least privilege, explicit ownership filters, and fail-closed tests.

## 5. Unresolved decisions

| ID | Question |
|---|---|
| U-04 | Which narrowly scoped elevated operations (e.g. account deletion) require privileged credentials, and how are they isolated? |
| U-06 | Email provider, Auth email templates and rate limits. |
| U-08 | Hosting providers and regions for frontend and backend (merged with former U-16). |
| U-11 | Exact deletion workflow for Storage, database data and Auth identity. |
| U-14 | Database health checks and monitoring beyond `/health`. |
| U-15 | Which permitted job-source integrations to prioritise in Phase 2. |

## 6. Recommendations

- **R-01 (implemented):** automated checks of runtime role attributes, ownership, RLS state and grants (`backend/tests/test_db_isolation.py`).
- **R-02 (implemented):** append-only activity events (the app has no UPDATE/DELETE on `application_events`).
- **R-03:** use `JSONB` only for genuinely flexible metadata.
- **R-04 (implemented for current tables):** new tables must enable and force RLS; migration 0002 includes a guard that fails if any `jobpilot` table lacks it.
- **R-05 (approved):** user records are initialised by an idempotent backend flow after authentication, not a database trigger.

## 7. Change log

- **5 Dec 2026: A-07 changed** from psycopg to pg8000. Windows Smart App Control on the development machine blocks psycopg's compiled libraries. pg8000 is pure Python, officially supported by SQLAlchemy, and supports verified TLS.
- **5 Dec 2026:** A-15 to A-20 approved by the owner; Stage 3 closed.

## 8. Change control

When a decision changes: update this register first, then `README.md` and `DEVELOPMENT_ROADMAP.md` if affected. Do not claim a design is implemented until tests verify it.


## 9. Launch checklist (must be done before public launch)

- Turn Supabase **Confirm email** back on and configure a real email provider (U-06).
- Add a strict Content Security Policy to the frontend (A-17).
- Run PDF/DOCX parsing in a separate process with a hard time limit.
- Enforce an upload size limit at the hosting layer.
- Move to a paid AI tier so user content is not used to train models (A-22).
- Plan the Next.js 16 upgrade (middleware is renamed).
- Implement account deletion and data export (DA-11).
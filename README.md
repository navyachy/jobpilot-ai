# JobPilot AI

A multi-user, AI-assisted job-search and application workspace. JobPilot AI helps job seekers organise their search, evaluate role suitability, prepare evidence-based application materials, track applications, and manage recruiter outreach and follow-ups.

> **Project status — 3 December 2026**
> - Milestone 1: application skeleton implemented, tested, committed, and pushed to the private GitHub repository.
> - Supabase project created.
> - Migration 0001 (security roles and private schema) applied to the hosted Supabase project and verified on 3 December 2026.
> - No application database tables, RLS policies, or runtime database credentials have been created.
> - Supabase Auth is not yet integrated into the application, and JWT validation is not implemented.
> - No resume upload, job-matching, AI, application-tracking, or email features are implemented.
> - User-data isolation and authentication security are not yet implemented. Only the role and private-schema foundation is in place.

## Product principles

- Multi-user separation is foundational.
- Users remain in control of applications, messages, and consequential actions.
- Job eligibility, candidate suitability, and opportunity quality are separate assessments.
- Generated application content must be grounded in user-provided evidence.
- The product must not fabricate qualifications, contacts, listings, statuses, or outcomes.
- The application never submits job applications automatically.
- Automation must be visible, pausable, auditable, and recoverable.

## Approved technology direction

| Layer | Approved direction |
|---|---|
| Frontend | Next.js + TypeScript |
| Backend | Python + FastAPI |
| Database | Supabase PostgreSQL |
| Authentication | Supabase Auth |
| Database access | SQLAlchemy + psycopg from FastAPI |
| Schema migrations | Supabase CLI SQL migrations; sole migration source of truth |
| AI during early development | Mock provider; live provider not selected |
| MVP job entry | Manual entry only |
| Repository | Private GitHub repository |
| Architecture | Modular monolith in a monorepo; separate frontend and backend runtimes |

See `docs/DECISIONS.md` for the authoritative decision register. If another document conflicts with it, resolve the conflict rather than silently choosing one.

## Repository layout

```text
jobpilot-ai/
├── frontend/
├── backend/
├── docs/
└── supabase/
    └── migrations/
```

The current repository contains the frontend and backend skeletons, documentation, environment templates, and the Supabase migrations directory. The directory layout does not imply that database migrations or application features already exist.

## Current implementation

### Backend
- FastAPI application entry point.
- CORS configuration loaded through application settings.
- `GET /health` health endpoint.
- Basic pytest health test.

### Frontend
- Next.js + TypeScript application.
- Landing/skeleton page.
- Reads `NEXT_PUBLIC_API_BASE_URL`.
- Calls the backend health endpoint and displays connection status.

### Database security foundation
- Migration 0001: `supabase/migrations/20261203191500_security_roles_and_private_schema.sql`.
- Applied to the hosted `jobpilot-ai` project (ref `zrgphwixyetahmvmacem`) on 3 December 2026. Local and remote migration histories match.
- Before deployment, the exact migration and its full rollback were tested on disposable PostgreSQL 17.12.
- Verified on the hosted project:
  - Restricted NOLOGIN roles `jobpilot_owner` and `jobpilot_app` exist with all restricted attributes.
  - The private `jobpilot` schema is owned by `jobpilot_owner`.
  - `jobpilot_app` has schema USAGE but not CREATE.
  - `anon`, `authenticated`, and `service_role` have no schema USAGE.
  - Future functions created by `jobpilot_owner` grant no EXECUTE to PUBLIC.
- Data API: the pre-migration audit found the exposed schemas were `graphql_public` and `public`. The `jobpilot` schema did not yet exist at that time. Verification with actual publishable-key requests after the migration is pending.
- Not yet implemented: application tables, RLS policies, identity helper, runtime database credentials, JWT validation, and user-data isolation.

See `docs/SECURITY_FOUNDATION_MIGRATION_PLAN.md` for the verification record and remaining stages, and `docs/DECISIONS.md` for the approved role design.

### Verified checks
- Backend pytest: one test passed at the Milestone 1 checkpoint.
- Frontend production build: passed.
- Frontend type check: passed.
- Live frontend-to-backend health request: verified.
- Changes committed as `cd39f4b` (`Complete Milestone 1 application skeleton`) and pushed to `main`.

These are checkpoint results, not a claim that later changes have been tested.

## Development prerequisites and setup

The development environment used for the Milestone 1 checkpoint was:
- Windows 11, x64
- Python 3.13.16
- Node.js 26.14.0
- npm 11.21.3
- Git 2.55.0.windows.2

These are recorded as tested environment versions, not as a final supported-version policy. Runtime support policy remains unresolved; do not upgrade or downgrade versions solely to make this document look current.

Use the commands and dependency versions in the checked-in manifests and component READMEs as the source of truth. Before running setup commands, inspect:
- `backend/requirements.txt`
- `backend/README.md`
- `frontend/package.json`

The current skeleton can run locally without Supabase CLI. Supabase CLI is required before creating or applying the project's database migrations. Docker is required only if the team chooses to run the Supabase local development stack.

Typical local services:
- Frontend: `http://localhost:3000`
- Backend: `http://localhost:8000`
- Backend health endpoint: `http://localhost:8000/health`

Do not commit real `.env` files or credentials. Start from the relevant `.env.example` templates and supply secrets only in local environment files excluded by `.gitignore`.

## Supabase and credentials

A Supabase project named `jobpilot-ai` exists in the `JobPilot AI` organisation, in the Mumbai region. The project currently uses the free plan.

The frontend may use the Supabase **publishable key** in a `NEXT_PUBLIC_*` variable when browser-side Supabase functionality is deliberately implemented. A publishable key is not a database password. Never put a Supabase secret key, legacy service-role key, database password, JWT signing secret, or other privileged credential in frontend code or any `NEXT_PUBLIC_*` variable.

The intended browser-to-backend API pattern is:

```text
Browser -- Authorization: Bearer <Supabase access token> --> FastAPI
```

FastAPI must validate the token before trusting its identity claims. The database security foundation is only partly implemented. Migration 0001 created the restricted roles and the private schema, but neither role can log in yet, and no application tables or RLS policies exist. Do not connect FastAPI using the PostgreSQL `postgres` role for normal user requests.

## Current next milestone

**Next action:** Resolve U-09, then prepare the Stage 3 identity-helper design for review. See `docs/SECURITY_FOUNDATION_MIGRATION_PLAN.md` for the full stage sequence. No further database changes should occur before explicit approval.

The remaining Supabase security foundation work is:
1. Inspect project JWT signing configuration without rotating keys.
2. Inspect available PostgreSQL connection modes and networking requirements.
3. Audit Data API exposure, schema access, grants, and default privileges.
4. Finalise the transaction identity design. The restricted roles were created by Migration 0001; runtime login credentials are not yet configured.
5. Create further reviewed SQL migrations and database-level isolation tests. Migration 0001 (roles and private schema) is applied and verified; RLS and application-table migrations are pending.
6. Implement and test JWT validation and authenticated API access.
7. Implement frontend authentication and end-to-end isolation tests.

Do not implement resume uploads or other user-data features before the database isolation and authentication foundation is tested.

## Documentation

- `docs/DECISIONS.md` — authoritative approved decisions, design directions, unresolved questions, and recommendations.
- `docs/PRODUCT_REQUIREMENTS.md` — product behaviour and trust requirements.
- `docs/MVP_SCOPE.md` — MVP boundaries and staged delivery.
- `docs/ARCHITECTURE.md` — system and security architecture.
- `docs/SECURITY_REQUIREMENTS.md` — security requirements and verification criteria.
- `docs/IMPLEMENTATION_PLAN.md` — execution sequence and gates.
- `docs/DEVELOPMENT_ROADMAP.md` — staged product roadmap.
- `docs/TECHNICAL_OPTIONS.md` — historical technology research and current resolution map.

## Non-goals for the MVP

- Scraping LinkedIn, Naukri, Indeed, or other sites.
- Automatically submitting job applications.
- Automatically sending recruiter messages or emails.
- Guessing recruiter email addresses.
- Claiming guaranteed interviews, replies, or job offers.
- Selecting a live AI provider before privacy, pricing, and quality comparisons are completed.

# JobPilot AI

A multi-user, AI-assisted job-search and application workspace. JobPilot AI helps job seekers organise their search, evaluate role suitability, prepare evidence-based application materials, track applications, and manage recruiter outreach and follow-ups.

> **Project status — 3 December 2026**
> - Milestone 1: application skeleton implemented, tested, committed, and pushed to the private GitHub repository.
> - Supabase project created.
> - No application database tables or SQL migrations have been created.
> - Supabase Auth is not yet integrated into the application.
> - No resume upload, job-matching, AI, application-tracking, or email features are implemented.
> - Database isolation and authentication security are design work, not completed controls.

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

See `DECISIONS.md` for the authoritative decision register. If another document conflicts with it, resolve the conflict rather than silently choosing one.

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

FastAPI must validate the token before trusting its identity claims. The database security foundation is not implemented yet. Do not connect FastAPI using the PostgreSQL `postgres` role for normal user requests.

## Current next milestone

The next work is a read-only inspection and approved design of the Supabase security foundation:
1. Inspect project JWT signing configuration without rotating keys.
2. Inspect available PostgreSQL connection modes and networking requirements.
3. Audit Data API exposure, schema access, grants, and default privileges.
4. Finalise the restricted application database role and transaction identity design.
5. Create reviewed SQL migrations and database-level isolation tests.
6. Implement and test JWT validation and authenticated API access.
7. Implement frontend authentication and end-to-end isolation tests.

Do not implement resume uploads or other user-data features before the database isolation and authentication foundation is tested.

## Documentation

- `DECISIONS.md` — authoritative approved decisions, design directions, unresolved questions, and recommendations.
- `PRODUCT_REQUIREMENTS.md` — product behaviour and trust requirements.
- `MVP_SCOPE.md` — MVP boundaries and staged delivery.
- `ARCHITECTURE.md` — system and security architecture.
- `SECURITY_REQUIREMENTS.md` — security requirements and verification criteria.
- `IMPLEMENTATION_PLAN.md` — execution sequence and gates.
- `DEVELOPMENT_ROADMAP.md` — staged product roadmap.
- `TECHNICAL_OPTIONS.md` — historical technology research and current resolution map.

## Non-goals for the MVP

- Scraping LinkedIn, Naukri, Indeed, or other sites.
- Automatically submitting job applications.
- Automatically sending recruiter messages or emails.
- Guessing recruiter email addresses.
- Claiming guaranteed interviews, replies, or job offers.
- Selecting a live AI provider before privacy, pricing, and quality comparisons are completed.

# JobPilot AI

A multi-user, AI-assisted job-search and application workspace. JobPilot AI helps job seekers organise their search, evaluate role suitability, prepare evidence-based application materials, track applications, and manage follow-ups.

## Project status — 5 December 2026

| Area | Status |
|---|---|
| Application skeleton (Next.js + FastAPI, health check) | Implemented and verified |
| Migration 0001: restricted roles and private `jobpilot` schema | Applied and verified (3 Dec) |
| Migration 0002: first-slice tables, forced RLS, runtime login | Applied and verified by 11 automated isolation tests (5 Dec) |
| JWT signing inspection | Done: ES256 via JWKS |
| FastAPI JWT verification and user initialisation | Next |
| Frontend Supabase Auth | Not started |
| Product features (profile, jobs, applications, resume, AI) | Not started |

`docs/DECISIONS.md` is the authoritative decision register.

## Product principles

- Multi-user separation is foundational.
- Users stay in control of applications, messages and consequential actions.
- Eligibility, suitability and opportunity quality are separate assessments.
- Generated content must be grounded in user-provided evidence.
- Never fabricate qualifications, contacts, listings, statuses or outcomes.
- Never submit applications automatically.
- Automation must be visible, pausable, auditable and recoverable.

## Technology

| Layer | Choice |
|---|---|
| Frontend | Next.js + TypeScript |
| Backend | Python + FastAPI |
| Database | Supabase PostgreSQL, private `jobpilot` schema |
| Authentication | Supabase Auth (ES256 tokens, verified in FastAPI via JWKS) |
| Database access | SQLAlchemy + pg8000, as restricted role `jobpilot_app` via the session pooler |
| Migrations | Supabase CLI (`npx supabase db push --remote`) |
| AI | Mock provider; live provider not selected |
| Job entry (MVP) | Manual only |

## How user isolation works

1. FastAPI verifies the user's Supabase access token.
2. It opens a short transaction as `jobpilot_app` and sets `app.user_id` for that transaction only (`user_transaction()` in `backend/app/db/session.py`).
3. Forced RLS policies only expose rows whose `user_id` matches. With no identity set, every query returns nothing.
4. Composite foreign keys prevent any row from referencing another user's data.

This is verified by `backend/tests/test_db_isolation.py`.

## Local setup (Windows PowerShell)

```powershell
cd backend
python -m venv .venv
# Windows Smart App Control blocks SQLAlchemy's compiled extensions; install it pure-Python:
$env:DISABLE_SQLALCHEMY_CEXT = "1"
.\.venv\Scripts\python.exe -m pip install --no-binary sqlalchemy -r requirements.txt
Copy-Item .env.example .env   # then fill in real values
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8000
```

Run tests from `backend`:

```powershell
.\.venv\Scripts\python.exe -m pytest -v
```

Database tests are skipped if database settings are missing from `backend/.env`.

Frontend: see `frontend/README.md`. Local URLs: frontend `http://localhost:3000`, backend `http://localhost:8000`, health `http://localhost:8000/health`.

## Credentials

- Never commit `.env` files. `backend/.env` holds the `jobpilot_app` password and pooler host.
- The frontend may use only the Supabase **publishable** key.
- Never put the `postgres` password, a service-role/secret key, or any privileged credential in the backend runtime or the frontend.

## Next milestone

Security foundation, remaining work:
1. FastAPI JWT verification, account-state check and idempotent user initialisation.
2. Frontend sign-up, login and password reset (`@supabase/ssr`).
3. End-to-end test with two real users.

Then the first usable product slice: profile and preferences, manual job entry, deterministic filters, save/reject, and application tracking.

## Documentation

Maintained:
- `docs/DECISIONS.md`: decisions and open questions (authoritative).
- `docs/DEVELOPMENT_ROADMAP.md`: milestones.

Reference (product definition):
- `docs/PRODUCT_REQUIREMENTS.md`
- `docs/MVP_SCOPE.md`
- `docs/ARCHITECTURE.md`

Historical, not maintained:
- `docs/SECURITY_REQUIREMENTS.md`
- `docs/SECURITY_FOUNDATION_SPECIFICATION.md`
- `docs/SECURITY_FOUNDATION_MIGRATION_PLAN.md`
- `docs/IMPLEMENTATION_PLAN.md`
- `docs/TECHNICAL_OPTIONS.md`

## Non-goals for the MVP

Scraping job platforms, automatic application submission, automatic message sending, guessing email addresses, outcome guarantees, and a live AI provider before review.
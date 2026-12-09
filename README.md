# JobPilot AI

A multi-user, AI-assisted job-search workspace. JobPilot finds real, current jobs from licensed sources, checks each one against what you want, shows how well it fits your confirmed profile (with honest gaps), and helps you prepare and track applications. It never applies or sends messages for you, and it never invents facts about you.

## Status - 9 December 2026

| Area | Status |
|---|---|
| Sign-up, login, password reset (Supabase Auth, ES256 tokens verified in FastAPI) | Done, tested |
| Per-user isolation (forced RLS, restricted `jobpilot_app` role) | Done, tested |
| Resume upload (text only) and AI-suggested profile, grounded in the resume | Done, tested |
| Profile and job preferences | Done, tested |
| Automatic job discovery (Adzuna, title-precise, duplicates flagged) | Done, tested |
| Matching: requirement checks (no AI) and evidence-grounded AI fit, with claim check | Done, tested |
| Applications: status history, follow-ups, dashboard route | Done, tested |
| Application packs: summary, cover letter, answers, with sentence-level claim review | Done, tested |
| Deployment (free beta stack) | Next |
| Jooble, company watchlist, referral and outreach drafts | Planned |

133 backend tests. `docs/DECISIONS.md` is the authoritative decision register.

## Product principles

- Strict separation between users.
- Users stay in control: no automatic applications or messages.
- Eligibility, fit and opportunity quality are separate.
- AI output must be grounded in the user's confirmed facts; unsupported claims are removed or flagged.
- Never fabricate qualifications, contacts, listings, statuses or outcomes.
- Never promise interviews or offers.

## Technology

| Layer | Choice |
|---|---|
| Frontend | Next.js 15 + TypeScript, `@supabase/ssr` cookie sessions |
| Backend | Python + FastAPI |
| Database | Supabase PostgreSQL, private `jobpilot` schema, forced RLS |
| Database access | SQLAlchemy + pg8000 as `jobpilot_app` via the session pooler, TLS verified |
| Auth | Supabase Auth; FastAPI verifies ES256 tokens against JWKS |
| AI | Adapter in `backend/app/ai/provider.py`; mock by default, Gemini when `AI_PROVIDER=gemini` |
| Job sources | Adzuna (licensed API); manual entry |
| Migrations | Supabase CLI (`npx supabase db push --remote`) |

## How user isolation works

1. FastAPI verifies the Supabase access token.
2. It opens a short transaction as `jobpilot_app` and sets `app.user_id` for that transaction only (`user_transaction()` in `backend/app/db/session.py`).
3. Forced RLS policies only expose the user's rows; with no identity set, nothing is visible.
4. Composite foreign keys stop any row referencing another user's data.
5. AI and job-source calls happen outside database transactions.

## Local development (Windows)

Backend (port 8010, because Windows reserves 8000 on the development machine):

```powershell
cd backend
python -m venv .venv
# Windows Smart App Control blocks SQLAlchemy's compiled extensions; install it pure-Python:
$env:DISABLE_SQLALCHEMY_CEXT = "1"
.\.venv\Scripts\python.exe -m pip install --no-binary sqlalchemy -r requirements.txt
Copy-Item .env.example .env   # then fill in real values
.\.venv\Scripts\python.exe -m uvicorn app.main:app --reload --port 8010
```

Frontend:

```powershell
cd frontend
npm install
# frontend/.env.local: NEXT_PUBLIC_SUPABASE_URL, NEXT_PUBLIC_SUPABASE_PUBLISHABLE_KEY,
# NEXT_PUBLIC_API_BASE_URL=http://localhost:8010
npm run dev
```

Checks before every commit:

```powershell
cd backend;  .\.venv\Scripts\python.exe -m pytest -q
cd frontend; npm run typecheck
```

Tests always use the mock AI and fake job sources. Database tests run inside transactions that are rolled back.

Diagnostics: `python -m scripts.check_ai` and `python -m scripts.check_adzuna` (from `backend`).

## Credentials

- Never commit `backend/.env` or `frontend/.env.local`.
- The frontend uses only the Supabase publishable key.
- The backend never uses the `postgres` role or a service-role key at runtime.

## Documentation

Maintained: `docs/DECISIONS.md` (authoritative), `docs/DEVELOPMENT_ROADMAP.md`, this README.
Reference: `docs/PRODUCT_REQUIREMENTS.md`, `docs/MVP_SCOPE.md`, `docs/ARCHITECTURE.md`.
Historical, not maintained: the security specification, migration plan, implementation plan and technical options documents.
# Implementation Plan — JobPilot AI (Milestones 0 & 1)

> **Purpose:** A practical, beginner-friendly, step-by-step plan to set up the workspace (**Milestone 0**) and build the landing page, authentication, and multi-user isolation foundation (**Milestone 1**) in Antigravity—without installing unnecessary tools or writing premature features.

---

## 1. Windows Software Prerequisites to Verify

Before starting Milestone 0, verify the following tools on Windows (via PowerShell). No packages or tools have been checked or installed yet.

| Software | Minimum / Recommended Version | Why Needed | Windows Verification Command |
| :--- | :--- | :--- | :--- |
| **Git** | `2.40+` | Version control for the existing GitHub repository | `git --version` |
| **Node.js (LTS)** | `20.x LTS` or `22.x LTS` | Runs Next.js TypeScript frontend and tooling | `node --version` |
| **npm** (or `pnpm`) | Bundled with Node (`10.x+`) | Installs frontend packages (`npm` keeps Windows setup simplest; `pnpm` is optional) | `npm --version` |
| **Python** | `3.11` or `3.12` (recommended for library wheel compatibility) | Runs FastAPI backend, Pydantic, PDF/DOCX extraction, and tests | `python --version` |
| **pip & venv** | Bundled with Python | Creates isolated backend virtual environment (`.venv`) | `python -m pip --version` |
| **Code Editor / IDE** | Antigravity / VS Code | Editing code and running local dev servers | *(Active)* |

### Optional / Helpful (Can Wait Unless Needed)
- **Supabase CLI:** Helpful later if managing SQL migrations from CLI, though SQL migrations can also be run via the Supabase Dashboard SQL Editor initially.
- **Docker Desktop:** **Not required** if connecting to a hosted Supabase project during development.

### Important Windows / OneDrive Note
This repository currently resides inside a **OneDrive-synced directory** (`Documents\Projects\jobpilot-ai`). Installing thousands of files inside `frontend/node_modules` and `backend/.venv` within OneDrive frequently causes slow builds and Windows file-locking (`EPERM`) errors. Before Milestone 0 installs dependencies, decide whether to exclude/pause OneDrive sync on this folder or clone the GitHub repo to a non-OneDrive local path (such as `C:\dev\jobpilot-ai`).

---

## 2. Accounts & Services Breakdown

### Required for Milestone 0 & Milestone 1
1. **GitHub Account & Existing Repository:** Already exists; used for commits, branches, and PRs.
2. **Supabase Account & Project (1 project for dev):** Required for PostgreSQL database, Supabase Auth (signup, login, password reset), and private Storage bucket setup. *(Not created yet—created during Milestone 0 when ready.)*

### Required Later in MVP (Milestone 2–5)
3. **One Live AI Provider Account & API Key (Gemini, Claude, or OpenAI):** **Not needed for Milestones 0–1** (and Milestones 2–5 can start in **Mock Mode** with zero API cost). Needed once you want to test real AI resume parsing, matching, and drafting, after verifying pricing and data-retention terms.

### Can Wait Until Post-MVP (Phase 2 / Phase 3)
4. **Custom Transactional Email / SMTP (e.g., Resend / Postmark):** Wait unless Supabase's built-in development auth email rate limits block password-reset testing.
5. **Hosting Accounts (e.g., Vercel for Next.js, Render/Railway/Fly for FastAPI):** Wait until MVP works cleanly end-to-end locally.
6. **Job Board APIs (Adzuna API, ATS connectors):** Deferred to Phase 2 (MVP uses manual job entry only).
7. **Google Cloud Console (Gmail OAuth):** Deferred to Phase 3.

---

## 3. MVP Features vs. Later Enhancements (Updated for Approved Decisions)

| Status | Feature Set | Notes |
| :--- | :--- | :--- |
| **Required MVP (Phase 1)** | - Landing page, registration, login, password reset (via Supabase Auth)<br>- Resume upload (PDF/DOCX/TXT) -> private Supabase Storage -> text extraction & editable Verified Profile<br>- Job preferences & deterministic hard filters<br>- **Manual job entry only** + duplicate detection<br>- Transparent job matching (matched + missing qualifications)<br>- Tailored summary, cover letter, and Q&A drafts + **Claims Verification** (no auto-submit)<br>- Application tracker pipeline<br>- Manual recruiter contacts + approval-gated outreach drafts (no auto-send)<br>- In-app follow-up reminders & summary dashboard<br>- Per-user Activity Log, Retry action, and **Pause Automation** toggle<br>- Privacy settings (AI consent), JSON/CSV data export, and permanent account deletion | Every core principle (truthfulness, human approval, tenant isolation, export/delete, auditability) is included in Phase 1. |
| **Later Enhancements (Phase 2)** | - Permitted automated job-board discovery (approved ATS boards / Adzuna API)<br>- Manual email paste analysis for status updates<br>- Formatted PDF/DOCX draft export<br>- Scheduled background syncs & worker queues<br>- Outbound email reminders / `.ics` export<br>- Funnel charts & multiple preference presets | Deferred to keep MVP focused, beginner-friendly, and free of external job-API terms/scraping complexity. |
| **Later Enhancements (Phase 3)** | - Gmail read-only OAuth integration<br>- User-approved direct email sending<br>- Semantic embedding search | Requires Google OAuth security verification and stricter token-lifecycle controls. |

---

## 4. Step-by-Step Plan: Milestone 0 (Workspace & Skeleton Setup)

**Goal:** Prepare the repo structure, verify prerequisites, connect a clean Supabase project, and confirm both empty apps boot and pass a health check.

### Step 0.1 — Verify Local Environment & Folder Path
1. Run `git --version`, `node --version`, `npm --version`, and `python --version` in PowerShell.
2. Confirm whether to keep working in the current path or move/clone to a non-OneDrive directory to avoid `EPERM` lock issues.
3. Resolve the open Milestone 0 decisions (folder layout, SQL migration approach, and Next.js-to-FastAPI auth transport).

### Step 0.2 — Create Repository Skeleton & `.gitignore`
1. Create top-level folders: `frontend/` and `backend/` (alongside existing `docs/` and `README.md`).
2. Create a strict root `.gitignore` excluding: `.env`, `.env.local`, `backend/.venv/`, `__pycache__/`, `frontend/node_modules/`, `frontend/.next/`, and local test artifacts.
3. Add `.env.example` templates in `frontend/` and `backend/` (placeholder variable names only—never real keys).

### Step 0.3 — Set Up Supabase Project (Manual Step by Owner)
1. Create one development Supabase project in the Supabase dashboard.
2. Record (only in local `.env` files, never in Git):
   - Project URL (`SUPABASE_URL` / `NEXT_PUBLIC_SUPABASE_URL`)
   - Publishable/Anon key (`NEXT_PUBLIC_SUPABASE_ANON_KEY`)
   - Server-only `SUPABASE_SERVICE_ROLE_KEY` (backend `.env` **only**)
   - Postgres connection string (`DATABASE_URL`, backend `.env` **only**)
3. Create a **private** Storage bucket named `resumes` (public access OFF).
4. Review Supabase Auth settings (email/password enabled; check redirect URL `http://localhost:3000/reset-password` and whether email confirmation should be toggled for quick local dev testing).

### Step 0.4 — Initialize FastAPI Backend (`backend/`)
1. Create a Python virtual environment (`backend/.venv`) and install minimal dependencies (`fastapi`, `uvicorn`, `pydantic-settings`, DB driver, `pytest`, `httpx`).
2. Create a modular structure: `app/main.py`, `app/core/config.py`, `app/db/`, `app/api/routes/health.py`.
3. Configure CORS to allow `http://localhost:3000`.
4. Implement `GET /api/health` returning app status and confirming DB connectivity.

### Step 0.5 — Initialize Next.js Frontend (`frontend/`)
1. Initialize Next.js with TypeScript (`App Router` recommended, minimal template—no extra UI libraries required yet unless chosen).
2. Add Supabase client helpers (`@supabase/supabase-js` / `@supabase/ssr`).
3. Create a minimal placeholder home page that calls FastAPI `GET /api/health` and displays "Backend Connected".

### Milestone 0 Exit Check
- `backend` boots on `http://localhost:8000` and `GET /api/health` returns `200 OK` with DB connected.
- `frontend` boots on `http://localhost:3000` and displays the backend health status.
- `git status` shows zero `.env` files, zero secrets, and zero build artifacts tracked.

---

## 5. Step-by-Step Plan: Milestone 1 (Landing Page, Auth & Multi-User Isolation)

**Goal:** Deliver public landing page, registration, login, password reset, and verified user isolation between two independent test accounts.

### Step 1.1 — Database Baseline Tables & RLS Policies
1. Create initial SQL migration for:
   - `user_settings` (`user_id` PK -> `auth.users.id`, `ai_processing_enabled`, `automation_paused`, timestamps)
   - `profiles` (`user_id` PK/FK, minimal initial columns so each registered user gets an isolated profile record)
   - `activity_logs` (initial audit table for recording auth/account events as needed)
2. Enable **Row-Level Security (RLS)** on all tables with policies restricting `SELECT`, `INSERT`, `UPDATE`, `DELETE` to `auth.uid() = user_id`.
3. Add a simple test/bootstrap flow (or database trigger / backend initialization on first `/api/me` call) to ensure `user_settings` exists for every new user.

### Step 1.2 — Backend JWT Auth Dependency (`backend/app/core/auth.py`)
1. Implement `get_current_user` FastAPI dependency:
   - Reads `Authorization: Bearer <token>` header.
   - Verifies the Supabase JWT signature, expiration, and claims (matching the project's JWKS/Auth configuration).
   - Returns authenticated `CurrentUser(id, email)`.
   - Returns `401 Unauthorized` for missing, malformed, or expired tokens.
2. Build `GET /api/me` returning the authenticated user's ID, email, and `user_settings` (scoped strictly to `current_user.id`).
3. Build a protected sample resource check (e.g., `GET/PATCH /api/settings`) to verify cross-user isolation early.

### Step 1.3 — Public Landing Page (`frontend/`)
1. Build `/` (Landing Page) clearly explaining:
   - What JobPilot AI does.
   - The core safety guarantees (no fabrication, no auto-submit, no unapproved outreach, export/delete control).
   - Clear "Sign Up" and "Log In" navigation links.

### Step 1.4 — Registration, Login & Logout Flows
1. Build `/register` page:
   - Email + password form with basic client validation + friendly error display.
   - Calls Supabase Auth `signUp`.
   - Handles email-confirmation vs. immediate-session state clearly.
2. Build `/login` page:
   - Calls Supabase Auth `signInWithPassword`.
   - Redirects authenticated users to `/dashboard` (placeholder authenticated workspace page).
3. Add **Log Out** button calling `signOut` and clearing local session state.

### Step 1.5 — Password Reset Flow
1. Build `/forgot-password` page:
   - Calls `supabase.auth.resetPasswordForEmail(email, { redirectTo: 'http://localhost:3000/reset-password' })`.
   - Always displays a generic message ("If an account exists for that email, a reset link has been sent") to prevent account enumeration.
2. Build `/reset-password` page:
   - Accepts the recovery session from Supabase redirect and calls `supabase.auth.updateUser({ password })`.

### Step 1.6 — Automated & Manual Isolation Verification
1. Write FastAPI `pytest` tests verifying:
   - Unauthenticated calls to `/api/me` and `/api/settings` return `401`.
   - Tampered/expired tokens return `401`.
   - User A cannot read or update User B's `user_settings` or `profiles` (must return `403` or `404` or strictly return only User A's row).
2. Perform manual browser walkthrough:
   - Register User A -> log in -> verify `/api/me` shows User A.
   - Log out -> register User B in an incognito window -> verify `/api/me` shows User B and zero User A data.
   - Test password reset flow end-to-end.

### Milestone 1 Exit Check
- Landing page, registration, login, logout, and password reset all work end-to-end.
- Protected FastAPI routes reject unauthenticated calls and enforce strict `user_id` isolation.
- Automated auth/isolation tests pass cleanly before moving to Milestone 2 (Resume Upload & Verified Profile).

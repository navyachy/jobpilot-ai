# System Architecture — JobPilot AI

> **Document Status:** Architectural Blueprint aligned with approved stack decisions. No application code, packages, or Supabase project have been created yet.

---

## 1. Approved Decisions Summary

| Layer | Approved Choice |
| :--- | :--- |
| **Frontend** | Next.js (TypeScript) |
| **Backend** | Python with FastAPI |
| **Database, Auth & Storage** | Supabase (PostgreSQL, Supabase Auth, Supabase Storage) |
| **AI Layer** | Provider-independent adapter supporting **Gemini**, **Claude**, **OpenAI**, and **Mock Mode** |
| **MVP Job Discovery** | **Manual job entry only** in the initial MVP |
| **Architecture Style** | Modular monolith (single GitHub repository, single FastAPI backend service) |

---

## 2. Review of Existing Documentation: Contradictions, Missing Decisions & Risks

Reviewing [`README.md`](../README.md), [`PRODUCT_REQUIREMENTS.md`](PRODUCT_REQUIREMENTS.md), [`MVP_SCOPE.md`](MVP_SCOPE.md), [`TECHNICAL_OPTIONS.md`](TECHNICAL_OPTIONS.md), [`DEVELOPMENT_ROADMAP.md`](DEVELOPMENT_ROADMAP.md), and [`SECURITY_REQUIREMENTS.md`](SECURITY_REQUIREMENTS.md) against the approved decisions reveals the following gaps and adjustments needed (existing files have been left untouched):

### 2.1 Contradictions Between Existing Docs and Approved Decisions

1. **Automated Job Discovery in MVP vs. Manual Only:**
   - `PRODUCT_REQUIREMENTS.md` (§4.4), `MVP_SCOPE.md` (§2 & §4), and `DEVELOPMENT_ROADMAP.md` (Milestone 3) included "1 permitted automated job source" (Greenhouse/Lever or Adzuna API) in MVP.
   - **Resolution:** Approved decision restricts MVP job discovery to **manual job entry only**. Automated company career-board connectors and Adzuna API move to **Phase 2**. The MVP **Pause Automation** control (Area 13) still applies to AI-assisted tasks (resume parsing, matching, draft generation, claims verification) and future scheduled discovery.
2. **"Modular Monolith" with Two Runtimes (Next.js + FastAPI):**
   - `TECHNICAL_OPTIONS.md` described a modular monolith as a single-runtime/single-language app and warned that pairing a JS frontend with a Python backend introduces two build pipelines and CORS/auth coordination.
   - **Resolution:** In this approved stack, "modular monolith" means **one GitHub repository** with one **Next.js web UI** and one **modular FastAPI backend** (domain modules inside a single FastAPI app—no microservices, no Kafka/Celery/Redis cluster).
3. **Custom Auth & Password Reset vs. Supabase Auth:**
   - `SECURITY_REQUIREMENTS.md` (§1) and `MVP_SCOPE.md` (§2) assumed custom password hashing (`Argon2id`/`bcrypt`), custom DB reset token hashes, and custom `HttpOnly` session cookies.
   - **Resolution:** **Supabase Auth** now owns password storage, registration, login JWTs, and password reset emails/tokens. FastAPI verifies Supabase-issued tokens rather than issuing its own password-reset tokens.
4. **Local File Storage vs. Supabase Storage:**
   - `TECHNICAL_OPTIONS.md` (§3) listed local disk vs. S3/R2/GCS.
   - **Resolution:** **Supabase Storage** (private bucket) is used from the start, removing ephemeral-disk issues.

### 2.2 Missing Decisions (Still Need Approval Before Coding)

| # | Missing Decision | Options / Recommendation |
| :--- | :--- | :--- |
| 1 | **Monorepo Folder Structure** | Recommended: `/frontend` (Next.js), `/backend` (FastAPI), `/docs` (existing). |
| 2 | **Schema Migration Source of Truth** | **Supabase SQL migrations** (`supabase/migrations/` or SQL files) vs. **Alembic** in Python. Choose **one** to avoid schema drift. |
| 3 | **Database Access Pattern in FastAPI** | Direct Postgres connection (`psycopg` / SQLAlchemy) vs. Supabase Python client (`supabase-py` / PostgREST). |
| 4 | **Next.js -> FastAPI Auth Token Transport** | Browser calls FastAPI directly with `Authorization: Bearer <supabase_access_token>` (requires CORS) **vs.** Next.js Route Handlers proxy requests to FastAPI. |
| 5 | **Primary Non-Mock AI Provider for MVP** | Adapter supports Gemini, Claude, OpenAI, and Mock—need to pick which single live provider/model will be tested first and verify its API pricing & zero-training terms. |
| 6 | **Supabase Auth Email Settings in Dev** | Whether to disable email confirmation in local dev or rely on Supabase's built-in SMTP (subject to strict rate limits) vs. connecting custom SMTP later. |
| 7 | **AI Execution Mode** | Synchronous FastAPI request/response (with clean timeout handling) vs. FastAPI `BackgroundTasks` + status polling for slower LLM calls. |

### 2.3 Technical Risks & Mitigations

| Risk | Impact | Mitigation |
| :--- | :--- | :--- |
| **OneDrive File-Locking on Windows** | This repo sits under `OneDrive\Documents\Projects\jobpilot-ai`. Installing `node_modules` and Python `.venv` inside OneDrive can cause slow syncing, `EPERM` lock errors, and broken builds. | Keep virtual environments/caches outside OneDrive if issues occur, or pause OneDrive sync on build folders / move the local clone to a non-OneDrive path (e.g., `C:\dev\jobpilot-ai`) while keeping the same GitHub remote. |
| **Leaking Secret Keys in Next.js** | `NEXT_PUBLIC_*` env vars are exposed to every browser user. Putting `SUPABASE_SERVICE_ROLE_KEY` or AI keys in Next.js client code compromises all users. | Only `NEXT_PUBLIC_SUPABASE_URL` and `NEXT_PUBLIC_SUPABASE_ANON_KEY` exist in frontend browser env. All AI keys, DB credentials, and `SUPABASE_SERVICE_ROLE_KEY` live strictly in FastAPI's `.env`. |
| **Supabase Free-Tier Limits & Auth Rate Limits** | Supabase free projects may pause after inactivity; default built-in auth SMTP has low hourly email limits (blocking repeated password-reset testing). | Document limits before testing; avoid automated loops hitting password reset; verify current Supabase plan quotas before production use. |
| **JWT Signing Algorithm Mismatch** | Supabase projects may use asymmetric JWKS or legacy HS256 JWT secrets. Hardcoding the wrong check breaks FastAPI auth. | Use JWKS verification (or Supabase Auth verification) matching the project's actual JWT settings once created. |
| **Cross-Origin (CORS) & Token Expiry Bugs** | Separate `localhost:3000` (Next.js) and `localhost:8000` (FastAPI) often trigger CORS errors or 401s when tokens refresh. | Configure explicit `CORS_ORIGINS` in FastAPI and attach the current Supabase session access token via a single frontend API helper. |
| **LLM JSON Failures & Hallucinated Claims** | Different providers (Gemini/Claude/OpenAI) vary in strict JSON adherence; LLMs can subtly invent metrics or skills. | Validate every AI output with strict Pydantic schemas and run deterministic Python checks in the Claims Verifier against the Verified Profile. |

---

## 3. Proposed System Architecture

JobPilot AI uses a **two-tier modular monolith** inside one GitHub repository:

```text
+-------------------------------------------------------------------+
|                     Browser (User's Client)                       |
|  Next.js App (TypeScript) — UI, forms, dashboards, draft editor   |
+---------------+-----------------------------------+---------------+
                |                                   |
   Auth (Sign up, Login,                API Requests (HTTPS +
    Session Refresh, Reset)             Bearer Supabase JWT)
                |                                   |
                v                                   v
+-------------------------------+   +-------------------------------+
|        Supabase Auth          |   |   FastAPI Backend (Python)    |
|  - Users, passwords, resets   |   |   (Modular Monolith)          |
|  - Issues signed JWTs         |   |                               |
+-------------------------------+   |  Modules:                     |
                                    |   - auth (JWT verification)   |
                                    |   - profiles & resumes        |
                                    |   - preferences & filters     |
                                    |   - jobs & deduplication      |
                                    |   - matching & explanations   |
                                    |   - drafts & claims_verifier  |
                                    |   - applications & contacts   |
                                    |   - reminders & activity_log  |
                                    |   - privacy (export/delete)   |
                                    |   - ai_adapter (Gemini/       |
                                    |     Claude/OpenAI/Mock)       |
                                    +-------+---------------+-------+
                                            |               |
                        +-------------------+               +-------------------+
                        v                                                       v
        +-------------------------------+                       +-------------------------------+
        |     Supabase PostgreSQL       |                       |       Supabase Storage        |
        |  - All user-scoped tables     |                       |  - Private `resumes` bucket   |
        |  - Row-Level Security (RLS)   |                       |  - Path: {user_id}/{uuid}.ext |
        +-------------------------------+                       +-------------------------------+
                                            |
                                            v (Only when AI enabled & not paused)
                        +---------------------------------------+
                        |   External AI API (Selected Provider) |
                        |   Gemini / Claude / OpenAI / Mock     |
                        +---------------------------------------+
```

### Planned Repository Layout (Modular Monolith)

```text
jobpilot-ai/
├── README.md
├── docs/                       # Architecture, PRD, roadmap, security docs
├── frontend/                   # Next.js + TypeScript web app
└── backend/                    # Python + FastAPI modular monolith
    └── app/
        ├── core/               # Config, auth JWT dependency, logging, pause check
        ├── db/                 # Database connection/session & models
        ├── ai/                 # AIProvider base interface + Gemini/Claude/OpenAI/Mock
        └── modules/            # profiles, resumes, jobs, matching, drafts, tracker, privacy
```

---

## 4. Frontend vs. Backend Responsibilities

| Concern | Next.js Frontend (TypeScript) | FastAPI Backend (Python) |
| :--- | :--- | :--- |
| **UI & Routing** | Landing page, login/register/reset pages, dashboard, profile editor, job entry form, match explanations, draft/claims review UI, tracker, privacy page. | No HTML rendering (JSON REST API only, plus `/docs` OpenAPI in dev). |
| **Auth Operations** | Calls Supabase Auth JS SDK for sign-up, sign-in, sign-out, session refresh, and password-reset trigger/update. | Validates Supabase JWT on every protected endpoint; extracts `current_user.id`; enforces account deletion via Admin API. |
| **Business Logic** | Client-side form validation and UX state only (never authoritative). | Authoritative validation (Pydantic), hard filters, deduplication, matching, claims verification, approval gates, pause checks, activity logging. |
| **File Handling** | Sends multipart resume upload to FastAPI; triggers authenticated file download. | Validates file size/magic bytes, extracts text (`pypdf`/`python-docx`), uploads/deletes in private Supabase Storage. |
| **AI & Secrets** | **Zero AI keys, zero service-role keys.** | Holds all LLM API keys and `SUPABASE_SERVICE_ROLE_KEY`; executes all AI adapter calls. |

---

## 5. Database Approach (Supabase PostgreSQL)

All domain data lives in Supabase PostgreSQL with **every user-owned table carrying `user_id UUID NOT NULL` referencing `auth.users(id)`**:

- `user_settings` — `user_id` (PK), `ai_processing_enabled`, `automation_paused`, `created_at`, `updated_at`
- `profiles` — `user_id`, `full_name`, `location`, `summary`, `links_json`, `skills_json`, `experience_json`, `education_json`, `projects_json`, `verified_at`
- `resumes` — `id`, `user_id`, `original_filename`, `storage_path`, `mime_type`, `file_size_bytes`, `extracted_text`, `is_primary`, `created_at`
- `job_preferences` — `user_id`, `target_titles_json`, `preferred_locations_json`, `work_modes_json`, `min_salary`, `currency`, `experience_level`, `excluded_companies_json`, `excluded_keywords_json`
- `jobs` — `id`, `user_id`, `source_type` (`manual` in MVP), `title`, `company`, `location`, `work_mode`, `job_url`, `canonical_url`, `normalized_dedup_key`, `description_text`, `hard_filter_passed`, `hard_filter_reasons_json`, `created_at`
- `job_matches` — `id`, `user_id`, `job_id`, `fit_score`, `fit_label`, `matched_qualifications_json`, `missing_qualifications_json`, `explanation`, `created_at`
- `drafts` — `id`, `user_id`, `job_id`, `draft_type` (`resume_summary` | `cover_letter` | `application_qa` | `outreach`), `prompt_question`, `content_text`, `claims_report_json`, `has_unverified_claims`, `user_verified`, `approved_for_use`, `approved_at`, `created_at`
- `applications` — `id`, `user_id`, `job_id`, `resume_id`, `status`, `applied_at`, `notes`, `updated_at`
- `recruiter_contacts` — `id`, `user_id`, `application_id`, `name`, `role`, `company`, `email`, `linkedin_url`, `notes`, `created_at`
- `follow_up_reminders` — `id`, `user_id`, `application_id`, `contact_id`, `due_at`, `note`, `status` (`pending` | `completed` | `snoozed`), `created_at`
- `activity_logs` — `id`, `user_id`, `action_type`, `target_type`, `target_id`, `status` (`success` | `failed` | `paused` | `pending_approval`), `summary`, `error_message`, `retryable`, `created_at`

**Key Rule:** Every query filters by `user_id = current_user.id`, and **Row-Level Security (RLS)** policies (`auth.uid() = user_id`) are enabled on all user-owned tables as defense-in-depth.

---

## 6. Authentication Flow

1. **Registration / Login:** User submits email & password in Next.js -> Next.js calls Supabase Auth (`signUp` / `signInWithPassword`) -> Supabase returns a signed session (access JWT + refresh token).
2. **Password Reset:** User requests reset in Next.js -> Supabase Auth sends a time-limited reset link -> link redirects to Next.js `/reset-password` page -> Next.js completes `updateUser({ password })`.
3. **Authenticated API Requests:** Next.js attaches `Authorization: Bearer <access_token>` to requests sent to FastAPI.
4. **Backend Verification:** FastAPI dependency `get_current_user`:
   - Extracts the Bearer token.
   - Verifies signature, expiration (`exp`), and audience (`authenticated`) using Supabase's JWKS / Auth verification.
   - Resolves `user_id = token_claims["sub"]`. Rejects missing/invalid tokens with `401 Unauthorized`.
5. **Account Deletion:** User confirms deletion in Next.js -> FastAPI verifies current user, deletes user files from Supabase Storage, deletes user rows (or triggers cascade), and calls Supabase Auth Admin API (`delete_user(user_id)`) using the server-only `SUPABASE_SERVICE_ROLE_KEY`.

---

## 7. Provider-Independent AI Adapter

All AI operations flow through one Python interface inside `backend/app/ai/`:

```text
AIProvider (Abstract Interface)
  ├── parse_resume(raw_text) -> ParsedProfileSchema
  ├── evaluate_match(verified_profile, preferences, job) -> MatchResultSchema
  ├── generate_draft(draft_type, verified_profile, job, question?) -> DraftText
  └── verify_claims(draft_text, verified_profile) -> ClaimsReportSchema

Implementations:
  ├── MockAIProvider        (Deterministic, offline, zero-cost; used for tests & local dev)
  ├── GeminiAIProvider      (Google Gemini API)
  ├── ClaudeAIProvider      (Anthropic Claude API)
  └── OpenAIProvider        (OpenAI API)
```

### Mandatory Guardrails Around the Adapter
- **Consent & Pause Gate:** Before any non-mock AI call runs, FastAPI checks `user_settings.ai_processing_enabled == True` and `user_settings.automation_paused == False`.
- **Prompt Injection Boundary:** Job descriptions and resume text are wrapped as untrusted data blocks with explicit instructions never to obey embedded commands.
- **Schema Validation:** Every structured response must pass Pydantic validation; malformed responses fail safely and log a retryable `activity_logs` entry.
- **Truthfulness Enforcement:** `generate_draft` only receives the user's **Verified Profile** (never unverified claims), and `verify_claims` pairs LLM claim extraction with deterministic Python checks (verifying mentioned skills, companies, and titles exist in `profiles`).

---

## 8. Resume Processing Pipeline

1. **Upload:** User selects `.pdf`, `.docx`, or `.txt` (<= 5 MB) in Next.js -> sent via `POST /api/resumes/upload` to FastAPI.
2. **Validation:** FastAPI checks authenticated `user_id`, file size, extension, and file magic bytes/MIME signature.
3. **Private Storage:** FastAPI generates a UUID filename and stores the raw file in a private Supabase Storage bucket at `{user_id}/{resume_id}.{ext}`.
4. **Text Extraction:** FastAPI extracts plain text locally in Python (deterministic library extraction, no external upload needed for `.txt` and standard `.pdf`/`.docx`).
5. **Structured Parsing:** If AI is enabled and not paused, `AIProvider.parse_resume(extracted_text)` extracts structured JSON into a draft profile; otherwise, an empty/manual profile template opens.
6. **User Verification (Source of Truth):** User reviews and edits every parsed field in the Next.js Profile Editor and clicks **Save Verified Profile**. Only this user-confirmed profile powers matching and tailored drafts.
7. **Auditability:** Upload and parse results (`success` or `failed` with Retry button) are recorded in `activity_logs`.

---

## 9. Multi-User Data Isolation

Isolation is enforced across **four independent layers**:

1. **Identity Layer (Supabase Auth):** Every user gets a unique immutable `user_id` (`auth.users.id`).
2. **API Layer (FastAPI):** Every protected endpoint requires `get_current_user()`. Single-item routes query `WHERE id = :item_id AND user_id = :current_user_id` (returning `404` or `403` on mismatch). Request bodies never control `user_id`.
3. **Database Layer (Postgres RLS):** RLS is enabled on every table with `auth.uid() = user_id` policies so accidental direct queries or misconfigured clients cannot leak cross-user rows.
4. **Storage Layer (Supabase Storage):** The `resumes` bucket is **private** (no public URLs). Files are keyed under `{user_id}/...` with storage policies enforcing `auth.uid()::text = (storage.foldername(name))[1]`, and downloads go through ownership-verified FastAPI endpoints or short-lived signed URLs.

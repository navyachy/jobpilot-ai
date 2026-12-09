# JobPilot AI - Decision Register

**Last updated:** 9 December 2026
**Purpose:** Authoritative record of project decisions. An AI assistant or implementer may recommend a decision; only the project owner approves it.

## 1. Status definitions

- **Approved:** accepted by the owner; implement consistently unless the owner changes it.
- **Direction approved:** direction accepted; details still need review.
- **Unresolved:** no final decision; do not silently choose an option with security, cost or product consequences.
- **Recommendation:** proposed, not yet required.

## 2. Project state (9 December 2026)

- Multi-user job-search workspace. Private repository `navyachy/jobpilot-ai`.
- Supabase project `jobpilot-ai` (ref `zrgphwixyetahmvmacem`, Mumbai, free plan) is the development database until launch (A-18).
- Migrations applied: 0001 roles and private schema; 0002 first-slice tables and RLS; 0003 resumes, confirmed profile, AI consent; 0004 job discovery; 0005 job assessments; 0006 application packs.
- Built and covered by 133 automated backend tests: auth, isolation, resumes with grounded AI suggestions, profile, preferences, Adzuna discovery, requirement checks and AI fit with claim check, applications with history and follow-ups, application packs with claim review.
- Frontend: landing, login, dashboard, jobs, job detail, applications, application detail with packs, profile, preferences.
- Not yet: deployment, Jooble, company watchlist, referral and outreach drafts, account deletion and data export.

## 3. Approved decisions

| ID | Decision |
|---|---|
| A-01 | Modular monolith, not microservices. |
| A-02 | Monorepo with `/frontend`, `/backend`, `/docs`, `/supabase`. |
| A-03 | Frontend: Next.js + TypeScript. |
| A-04 | Backend: Python + FastAPI. |
| A-05 | Supabase PostgreSQL is the application database. |
| A-06 | Supabase Auth owns registration, login, sessions and password reset. |
| A-07 | FastAPI uses SQLAlchemy + pg8000 (pure Python; psycopg is blocked by Windows Smart App Control on the development machine). |
| A-08 | Supabase CLI SQL migrations are the only migration system; push with `npx supabase db push --remote` after showing the owner the dry run. |
| A-09 | Browser-to-FastAPI requests use `Authorization: Bearer <Supabase access token>`. |
| A-10 | FastAPI validates the token signature and claims before trusting identity. |
| A-11 | Mock AI is the default provider; all tests use it. |
| A-12 | Job discovery from licensed APIs only (Adzuna now; Jooble and public company career-board APIs planned) plus manual entry. No scraping of LinkedIn, Naukri, Indeed or any other site. |
| A-13 | Multiple users with strict data separation. |
| A-15 | Identity: `set_config('app.user_id', ..., true)` per transaction; RLS compares `user_id` with `jobpilot.current_user_id()` and fails closed. The Stage 3 HMAC identity helper is closed and will not be built. |
| A-16 | Backend connects as `jobpilot_app` through the Supabase session pooler with TLS verified against Supabase's CA. |
| A-17 | Browser sessions use `@supabase/ssr` cookies; a strict CSP is added before public launch. |
| A-18 | No local Supabase. `jobpilot-ai` is the development database until launch; a separate production project is created at launch. |
| A-19 | Tokens are ES256; FastAPI verifies against JWKS with an ES256-only allowlist and checks iss, aud, exp, sub and role. |
| A-20 | Maintained docs: this register, README and the development roadmap. Security is verified by automated tests. |
| A-21 | Hidden-job features: target company watchlist and referral or outreach drafts that the user always sends. |
| A-22 | Free beta stack for 3-4 testers: Supabase free, Vercel free, Render free, Gemini free tier. Paid AI tier before public launch. |
| A-23 | AI provider for the beta: Gemini via the adapter; main `gemini-3.5-flash-lite`, fallback `gemini-3.1-flash-lite`, retries when busy. Only redacted text or the confirmed profile (without name or contact details) is sent. |
| A-24 | Resumes are stored as text only; up to 3 versions. The confirmed profile is one JSON document whose items have IDs for evidence references. |
| A-25 | Product promise: faster, stronger applications and earlier access to openings; never guaranteed interviews or offers. |
| A-26 | Matching has two layers: requirement checks from preferences (no AI; unstated salary, city or years never count against a job) and an AI fit (with consent) where every claim must cite a profile fact. Labels come from the score: strong 75+, stretch 50-74, weak below 50; no evidence caps the score at 40. |
| A-27 | Claim check: AI advice and application packs are scanned for strong claim words and numbers absent from the user's facts; matches are shown as "Check this", never silently accepted. User edits are checked the same way. |
| A-28 | Applications: statuses preparing, applied, assessment, interview, offer, rejected, withdrawn; every status change recorded; Applied sets a follow-up 7 days later in the user's timezone; offer, rejection or withdrawal clears it. |
| A-29 | Application packs: summary, cover letter (up to 250 words) and three answers, from the confirmed profile only; missing details become [placeholders]; the user's name is never sent to the AI. |
| A-30 | Development workflow: each step is delivered as one `step.ps1` script (ignored by git) that writes files and runs all checks. Backend runs locally on port 8010. |
| A-31 | Discovery precision: Adzuna is searched by job title, and any result whose title lacks a search word is skipped and counted. Searches are limited to once per 10 minutes per user. |

(A-14 was replaced by A-24.)

## 4. Security design directions

| ID | Direction | Status |
|---|---|---|
| DA-01 | Separate migration access from the runtime role. | Verified |
| DA-02 | `jobpilot_app` is not superuser, owner, or BYPASSRLS. | Verified by test |
| DA-03 | Verify the token before any user-data transaction; set identity per transaction. | Verified |
| DA-04 | Explicit `user_id` filters plus fail-closed RLS. | Implemented and tested |
| DA-05 | RLS enabled and forced on every table; a migration guard enforces it. | Verified |
| DA-06 | Composite ownership keys and foreign keys. | Verified |
| DA-07 | Isolation tests for reads, writes, forged ownership and cross-user references. | Verified |
| DA-08 | No browser access to private tables through the Data API. | Verified by test |
| DA-09 | No service-role key in the runtime. | Enforced |
| DA-10 | Inspect JWT signing before key changes. | Done |
| DA-11 | Account deletion: mark pending, block, idempotent cleanup, Auth identity last. | Pending (launch checklist) |
| DA-12 | External AI only with consent, checked immediately before each call. | Implemented |
| DA-13 | Isolation tested before user-data features. | Done |

Accepted limitation: `app.user_id` is not cryptographically authenticated. It protects against coding mistakes inside a trusted backend, not against a compromised backend or SQL injection. Parameterised SQL only.

## 5. Unresolved decisions

| ID | Question |
|---|---|
| U-04 | Which elevated operations (account deletion) need privileged credentials, and how are they isolated? |
| U-06 | Email provider and Auth email templates. |
| U-08 | Hosting details: planned Vercel (frontend) and Render (backend) free tiers; confirm regions and limits at deployment. |
| U-11 | Exact account deletion workflow. |
| U-14 | Monitoring beyond `/health`. |
| U-15 | Which company career boards to support first for the watchlist. |

## 6. Recommendations

- R-01 (implemented): automated checks of role attributes, ownership, RLS and grants.
- R-02 (implemented): append-only application events.
- R-03: JSONB only for flexible documents (profile, assessments, packs).
- R-04 (implemented): every new table must enable and force RLS; migrations include a guard.
- R-05 (implemented): user records are created by an idempotent backend flow.

## 7. Change log

- 5 Dec 2026: A-07 changed to pg8000; A-15 to A-20 approved; Stage 3 closed.
- 7 Dec 2026: A-12 changed to licensed-API discovery; A-21 to A-25 approved.
- 9 Dec 2026: A-26 to A-31 approved (matching, claim check, applications, packs, workflow, discovery precision).

## 8. Change control

Update this register first, then README and the roadmap. Do not call anything implemented until tests verify it.

## 9. Launch checklist

- Turn Supabase "Confirm email" back on and set up a real email provider (U-06).
- Add a strict Content Security Policy (A-17).
- Run PDF/DOCX parsing in a separate process with a hard time limit.
- Enforce upload size limits at the hosting layer.
- Move to a paid AI tier so user content is not used for training (A-22).
- Per-user daily limits on AI calls.
- Plan the Next.js 16 upgrade (middleware renamed).
- Account deletion and data export (DA-11).
- Privacy page explaining what is stored and what is sent to the AI.
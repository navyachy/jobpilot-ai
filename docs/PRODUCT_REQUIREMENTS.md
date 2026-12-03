# Product Requirements Document (PRD) — JobPilot AI

## 1. Product Vision & Purpose

**JobPilot AI** helps individual job seekers run an organized, honest, and effective job search. Instead of encouraging high-volume "one-click spam" applications or fabricated resumes, JobPilot AI focuses on:

- Finding genuinely suitable jobs based on hard constraints and profile fit.
- Explaining match strength and missing requirements transparently.
- Drafting tailored, truthful application materials anchored strictly to the user's verified profile.
- Tracking applications, recruiter contacts, and follow-up reminders in one workspace.
- Keeping users fully in control of every external action and all personal data.

### Multi-User Requirement

JobPilot AI is a **multi-user application**. Every registered user operates in an isolated workspace with their own:
- Account credentials and privacy settings
- Uploaded resumes and editable profile
- Job preferences and hard filters
- Discovered and manually saved jobs
- Match explanations and tailored drafts
- Application tracker entries and follow-up reminders
- Recruiter contacts and outreach drafts
- Automation activity logs and pause controls

---

## 2. Core Product Principles (Non-Negotiable Rules)

| Principle | Requirement |
| :--- | :--- |
| **Truthfulness / No Fabrication** | AI features must never invent skills, degrees, certifications, job titles, dates, metrics, or recruiter contact details. |
| **No Auto-Submit** | The system must never automatically submit job applications on third-party portals or job boards. |
| **No Unapproved Messaging** | The system must never send emails or messages without explicit user confirmation and approval. |
| **Transparent Matching** | Every match result must show matched qualifications, missing/unclear qualifications, and clear reasoning. |
| **API & ToS Compliance** | Job discovery must only use permitted APIs, documented public feeds, or manual user entry—never unauthorized scraping. |
| **Strict Tenant Isolation** | Users must never be able to read, modify, or infer another user's data. |
| **Data Portability & Deletion** | Users must be able to export their personal data and permanently delete their account and associated records. |
| **Auditable Automation** | Every automated or AI-assisted step must be logged, inspectable, retryable on failure, and pauseable by the user. |

---

## 3. Requirements Overview (Essential vs. Later Features)

All 14 product requirement areas are preserved below and categorized into:
- **Essential (MVP — Phase 1):** Required for a coherent, safe, end-to-end first release.
- **Later Phases (Phase 2 / Phase 3):** Valuable capabilities intentionally staged after the core workflow is solid, with explicit justification for why they are deferred.

---

## 4. Detailed Functional Requirements

### 4.1 Authentication & Landing Experience (Area 1)
- **Essential (MVP):**
  - Public landing page explaining JobPilot AI's purpose, truthful-AI guarantee, and privacy commitment.
  - User registration with email and password, plus email format and password strength validation.
  - Login and logout with secure session handling.
  - Password reset flow using time-limited, single-use reset tokens.
- **Later (Phase 2+):**
  - Optional OAuth/SSO sign-in (e.g., Google Sign-In) after core email/password auth is verified.
  - Multi-factor authentication (MFA / TOTP) for enhanced account security.

### 4.2 Resume Upload, Parsing & Editable User Profile (Area 2)
- **Essential (MVP):**
  - Upload at least one resume file (e.g., PDF, DOCX, or plain text) with file type and size validation.
  - Parse uploaded resume text into a structured, **user-editable profile** containing: contact info (name, location, links), summary, work experience (title, company, dates, bullet points), education, skills, and projects/certifications.
  - Explicit user review and editing of parsed fields so the user confirms their **Verified Profile (Source of Truth)**.
  - Support storing multiple uploaded resume versions per user (selecting a primary/default profile source).
- **Later (Phase 2+):**
  - Re-parsing diff view when uploading an updated resume (highlight new vs. changed items before overwriting).
  - Profile completeness score and targeted suggestions (e.g., missing dates or unquantified bullets—asking the user for facts, never inventing them).

### 4.3 Job Preferences & Hard Filters (Area 3)
- **Essential (MVP):**
  - Structured preference settings per user:
    - Target job titles / keywords
    - Preferred locations, time zones, and work mode (Remote / Hybrid / On-site)
    - Minimum compensation (optional, currency-aware)
    - Experience/seniority level
    - **Hard filters** (must-pass rules): excluded companies, excluded keywords, visa/work authorization constraints (if specified by user), required work mode.
  - Deterministic hard-filter evaluation that clearly flags why a job was filtered out (with ability for the user to inspect filtered jobs).
- **Later (Phase 2+):**
  - Saved filter presets / multiple job-search profiles (e.g., "Backend Engineer" vs. "Platform Engineer").

### 4.4 Job Discovery & Ingestion (Area 4)
- **Essential (MVP):**
  - **Manual Job Entry:** Form to add a job by pasting the job title, company, location, job URL, and full job description (essential fallback that works for any posting without violating any ToS).
  - **Permitted Job Source Integration (Bounded for MVP):** Support **at least one** compliant automated source, pending API/terms verification:
    - Public structured company career-board feeds where explicitly permitted by provider terms/public endpoints (e.g., documented Greenhouse or Lever public job-board JSON APIs for user-chosen companies), **and/or**
    - Adzuna API, **only if** API registration, rate limits, attribution rules, and commercial/non-commercial terms are verified and approved.
  - Store source metadata (`source_type`, `source_url`, `fetched_at`, `raw_source_id`) for traceability and compliance.
- **Later (Phase 2+):**
  - Additional approved company career-board connectors and scheduled background syncs.
  - Multi-source polling with configurable cadence and quota budgets.

> **Compliance Boundary:** Scraping websites that prohibit automated access in their `robots.txt` or Terms of Service (e.g., LinkedIn, Indeed, Glassdoor, or protected portals) is **permanently out of scope**.

### 4.5 Duplicate Detection & Transparent Job Matching (Area 5)
- **Essential (MVP):**
  - **Duplicate Detection:** Detect likely duplicate jobs within a user's workspace using normalized canonical URL matching and fuzzy matching on `(company_name, normalized_title, location)` before inserting or flagging duplicates for user merge/skip.
  - **Job Matching with Explanations:** Score and explain job fit against the user's Verified Profile and Preferences:
    - Overall fit label/score (e.g., Strong / Moderate / Weak fit, or 0–100 scale with clear rubric).
    - **Matched skills & experience** (citing items present in the user's profile).
    - **Missing or unverified qualifications** (explicitly listed so the user knows the gaps).
    - **Hard-filter check status** (Pass / Fail with exact reason).
- **Later (Phase 2+):**
  - Semantic embedding similarity combined with deterministic skill/experience checks for improved ranking on large job lists.
  - "Why this ranked higher/lower" side-by-side comparison across saved jobs.

### 4.6 Tailored Application Drafts (Area 6)
- **Essential (MVP):**
  - Generate user-reviewable **drafts** tailored to a specific job posting:
    - Tailored resume summary / highlight bullets
    - Cover letter draft
    - Common application-question drafts (user pastes a prompt/question from an application form and receives a tailored draft)
  - All outputs are **drafts only**: users edit, copy, or export them to submit manually.
  - Tone/length options (e.g., concise, standard) without altering factual claims.
- **Later (Phase 2+):**
  - Export tailored resume/cover letter drafts as formatted PDF or DOCX templates.
  - Saved reusable Q&A library of user-approved answers across applications.

### 4.7 Claims Verification Against User Profile (Area 7)
- **Essential (MVP):**
  - Every generated draft (resume summary, cover letter, Q&A, outreach) must pass a **Claims Verification** step against the user's Verified Profile:
    - Identify factual claims (skills, tools, job titles, employers, years of experience, certifications, metrics).
    - Cross-check each claim against the user's profile data.
    - Flag any claim that is **Unsupported / Unverified** or **Potentially Overstated** with a visible warning badge and side-by-side source reference.
    - Require user acknowledgment or correction before marking a draft "Ready to Use."
- **Later (Phase 2+):**
  - Inline sentence-level grounding links highlighting the exact profile bullet/experience supporting each sentence in a draft.

### 4.8 Application Tracking (Area 8)
- **Essential (MVP):**
  - Track each job through a clear status pipeline:
    - `Saved` -> `Drafting` -> `Ready to Apply` -> `Applied` -> `Interviewing` -> `Offer` / `Rejected` / `Withdrawn`
  - Record applied date, job URL, resume version used, linked drafts, and free-text notes.
  - Filter and search applications by status, company, date, or fit score.
- **Later (Phase 2+):**
  - Interview round sub-tracking (phone screen, technical, panel, debrief notes) and offer comparison notes.

### 4.9 Recruiter Contact Management & Outreach Drafts (Area 9)
- **Essential (MVP):**
  - Store recruiter/hiring contacts manually entered by the user (name, role, company, email or LinkedIn profile URL, notes, linked job/application).
  - **Strict rule:** The system must **never** guess, enrich, or fabricate recruiter email addresses or contact details.
  - Generate tailored outreach/follow-up message drafts anchored to the user's verified profile and the target job.
  - **Approval Gate:** Drafts can only be marked "Approved for Manual Copy/Send"; no automated email/message sending occurs.
- **Later (Phase 2+):**
  - Optional user-approved email sending via configured email integration (still requiring per-message explicit user approval).

### 4.10 Follow-Up Reminders (Area 10)
- **Essential (MVP):**
  - Create follow-up reminders linked to an application or recruiter contact (e.g., default suggestion 7 days after applying, or custom date/time).
  - Display due, overdue, and upcoming reminders clearly inside the application dashboard and tracker.
  - Allow marking reminders complete, snoozing, or editing dates.
- **Later (Phase 2+):**
  - Optional outbound reminder notifications (email digest or browser/calendar export `.ics`).

### 4.11 Dashboard & Basic Analytics (Area 11)
- **Essential (MVP):**
  - Home dashboard displaying:
    - Pipeline counts by application status
    - Top newly matched jobs awaiting review
    - Due / overdue follow-up reminders
    - Recent automation/activity events and any failed tasks needing attention
  - Basic conversion metrics (e.g., total saved, total applied, response/interview count).
- **Later (Phase 2+):**
  - Time-series charts (applications per week, response rates by match score tier or job source).

### 4.12 Email Analysis & Future Gmail Integration (Area 12)
- **Deferred from MVP — Planned in Two Later Stages:**
  - **Phase 2 — Manual Email Paste Analysis:** User pastes an email from a recruiter or ATS (e.g., interview invitation, assessment link, rejection notice). AI extracts suggested status update, dates, and recruiter contact (only if explicitly present in the pasted text) and proposes a tracker update for **user confirmation**.
  - **Phase 3 — Gmail Read-Only Integration:** Optional OAuth connection to Gmail (using minimal/restricted scopes) to detect application-related emails, classify them, and suggest tracker updates.
  - **Why deferred from MVP:** Google OAuth verification for restricted Gmail scopes, security review requirements, token lifecycle management, and noisy email parsing add substantial complexity and approval overhead unsuitable for an initial beginner release.

### 4.13 Automation Activity Logs, Approvals, Retry & Pause Controls (Area 13)
- **Essential (MVP):**
  - **Activity Log:** Audit trail per user recording system/AI actions (e.g., resume parsed, job fetched, match computed, draft generated, claims check run, outreach draft approved, export requested) with timestamp, status (`success`, `failed`, `pending_approval`, `paused`), and plain-English summary.
  - **Explicit Approvals:** Clear approval state for outreach drafts and any automated state change before external use.
  - **Retry Handling:** Failed parsing, job-source fetch, or AI generation tasks display a human-readable error and a **Retry** action (plus safe bounded automatic retries for transient API errors where appropriate).
  - **Pause Controls:** A prominent per-user **"Pause Automation / Job Discovery"** control that immediately halts scheduled/background discovery and AI batch jobs while keeping manual tracking fully usable.
- **Later (Phase 2+):**
  - Scheduled background worker queue with exponential backoff, dead-letter inspection, and per-source pause toggles.

### 4.14 Privacy Settings, Data Export & Account Deletion (Area 14)
- **Essential (MVP):**
  - **Privacy Settings:** Clear controls showing what data is stored, whether AI processing is enabled for the user's account, and visibility into third-party AI/job-API data sharing disclosures.
  - **Data Export:** One-click downloadable export (JSON bundle, optionally CSV for applications/jobs) containing the user's profile, preferences, jobs, applications, drafts, contacts, reminders, and activity logs.
  - **Account Deletion:** Authenticated, confirmation-gated permanent account deletion that removes or irreversibly purges all user records and uploaded resume files.
- **Later (Phase 2+):**
  - Configurable retention periods for old rejected jobs or activity logs, plus AI provider zero-retention verification badges once provider terms are confirmed.

---

## 5. Non-Functional Requirements

- **Beginner Maintainability:** Simple, modular architecture with clear separation between UI, business logic, AI prompts/verifiers, and database access.
- **Reliability:** Graceful degradation if an external AI provider or job API is temporarily unavailable (manual job entry, tracking, and editing must continue to work).
- **Observability:** Clear error messages in the UI and structured server logs (without leaking sensitive user PII or API keys).
- **Accessibility & UX:** Clean, responsive web UI usable on desktop and mobile browsers, with clear disclaimers distinguishing AI-generated drafts from verified user facts.

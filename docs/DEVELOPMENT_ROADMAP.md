# Development Roadmap — JobPilot AI

This roadmap orders development milestones by **strict technical dependencies** so that each stage builds on a working, testable foundation. No application code should be written until **Milestone 0** decisions are approved.

---

## Phase 1: MVP (First End-to-End Release)

### Milestone 0: Architecture Approval & Project Skeleton
- **Depends on:** Approval of open decisions in [`TECHNICAL_OPTIONS.md`](TECHNICAL_OPTIONS.md) and [`MVP_SCOPE.md`](MVP_SCOPE.md).
- **Deliverables:**
  - Confirmed tech stack, database, AI provider (with mock mode), and MVP job source.
  - Initialized project structure, dependency manifest, `.env.example`, `.gitignore`, and linter/test runner.
  - Initial database schema/migration setup and health-check route.
- **Verification:** App boots locally and connects to the database cleanly.

### Milestone 1: Landing Page, Multi-User Authentication & Tenant Foundation
- **Depends on:** Milestone 0.
- **Deliverables:**
  - Public landing page describing JobPilot AI and its core safety principles.
  - Registration, login, logout, and secure password reset flow.
  - Core `User` model and reusable ownership/authorization middleware (enforcing `user_id` scoping on every resource).
- **Verification:** Automated tests verifying two independent users cannot access each other's authenticated routes; password reset token expires and is single-use.

### Milestone 2: Resume Upload, Parsing, Verified Profile & Preferences
- **Depends on:** Milestone 1.
- **Deliverables:**
  - Secure resume upload (PDF/DOCX/TXT validation, private storage, upload metadata).
  - Resume text extraction + structured parsing into an editable **Verified Profile** (experience, skills, education, summary, projects).
  - Job Preferences & Hard Filters UI/storage (target roles, locations, work mode, min salary, excluded companies/keywords).
  - `AIProvider` adapter interface with a deterministic mock/test mode.
- **Verification:** User uploads a resume, edits parsed fields, saves hard filters, and confirms changes persist cleanly per user.

### Milestone 3: Job Ingestion (Manual + 1 Permitted Source), Deduplication & Hard Filters
- **Depends on:** Milestone 2.
- **Deliverables:**
  - Manual job entry form (title, company, location, URL, description).
  - Connector for the single approved automated job source (e.g., permitted public ATS board feed or Adzuna API, subject to terms verification).
  - Duplicate detection (canonical URL + normalized `(company, title, location)`).
  - Deterministic hard-filter evaluator explaining pass/fail status for each job.
- **Verification:** Importing or adding the same job twice flags/prevents duplicates; excluded companies/keywords are transparently flagged as filtered out.

### Milestone 4: Transparent Job Matching & Explanations
- **Depends on:** Milestone 2 & Milestone 3.
- **Deliverables:**
  - Matching engine comparing a job description against the user's Verified Profile and Preferences.
  - Match UI showing overall fit score/tier, **matched qualifications**, **missing qualifications**, and plain-English explanation.
- **Verification:** Match explanation accurately reflects skills present vs. absent in the user's Verified Profile without inventing experience.

### Milestone 5: Tailored Drafts & Claims Verification
- **Depends on:** Milestone 2 & Milestone 4.
- **Deliverables:**
  - Draft generators for: tailored resume summary, cover letter, and custom application-question answers.
  - **Claims Verification engine** comparing factual claims in generated drafts against the user's Verified Profile, surfacing warnings for any unverified/unsupported claim.
  - Draft review/edit screen with copy/export (`.txt`/`.md`) and explicit "Verified & Ready" user confirmation.
  - Guardrail ensuring no auto-submit capability exists anywhere in the app.
- **Verification:** Negative test confirms that if a draft introduces a skill or employer absent from the Verified Profile, the Claims Verifier flags it clearly.

### Milestone 6: Application Tracker, Recruiter Contacts, Outreach Drafts & Reminders
- **Depends on:** Milestone 1, Milestone 3 & Milestone 5.
- **Deliverables:**
  - Application Tracker pipeline (`Saved` -> `Drafting` -> `Ready to Apply` -> `Applied` -> `Interviewing` -> `Offer`/`Rejected`/`Withdrawn`) linked to jobs, resume versions, and drafts.
  - Recruiter contact management (manual entry only—never AI-fabricated) + outreach message drafts with explicit **User Approval** gate.
  - Follow-up reminders (due date, status, snooze/complete).
- **Verification:** User can transition an application across stages, attach a manually entered recruiter contact, approve an outreach draft, and see due/overdue reminders.

### Milestone 7: Dashboard, Activity Logs, Retry & Pause Controls
- **Depends on:** Milestones 2–6.
- **Deliverables:**
  - Home dashboard summarizing pipeline counts, top matched jobs, due follow-ups, and recent activity/errors.
  - Per-user **Automation Activity Log** recording parsing, job fetches, matches, draft generations, and approvals.
  - **Retry** action for failed tasks and a global per-user **Pause Automation** toggle that blocks automated/AI jobs while keeping manual tracking active.
- **Verification:** Enabling Pause blocks new job fetches and AI generations with a clear UI message; a simulated failed fetch appears in the log and succeeds on Retry.

### Milestone 8: Privacy Settings, Data Export, Account Deletion & MVP Hardening
- **Depends on:** Milestones 1–7.
- **Deliverables:**
  - Privacy settings page (AI processing consent toggle, data usage summary).
  - Full user data export (JSON bundle + optional CSV for applications).
  - Permanent cascade account deletion (removes DB records and stored resume files).
  - End-to-end walkthrough testing of all MVP security, isolation, and truthfulness checks.
- **Verification:** Complete MVP Demonstration Walkthrough (from `MVP_SCOPE.md`) passes cleanly across two separate user accounts.

---

## Phase 2: Post-MVP Usability & Intelligence Enhancements

*(Started only after MVP is stable and demonstrated)*

1. **Manual Email Paste Analysis:** Paste recruiter/ATS emails to extract suggested application status updates and interview dates (requiring user confirmation before modifying tracker state).
2. **Formatted Resume/Cover Letter Export:** Export verified tailored drafts to clean PDF/DOCX templates.
3. **Background Job Queue & Scheduled Syncs:** Lightweight worker queue for periodic discovery from multiple approved company career-board connectors with backoff retries and per-source pause controls.
4. **Enhanced Analytics & Saved Filter Presets:** Funnel conversion charts and multiple target role profiles.
5. **OAuth Login & MFA:** Social login options and TOTP two-factor authentication.
6. **Outbound Reminder Notifications:** Optional email digests or `.ics` calendar exports for follow-up reminders.

---

## Phase 3: External Email Integration & Advanced Features

*(Requires dedicated security/OAuth review and terms verification)*

1. **Gmail Read-Only OAuth Integration:** Connect Gmail with minimal scopes to detect application updates automatically, pending Google OAuth verification and security review.
2. **User-Approved Outreach Sending:** Optional ability to send user-approved outreach emails directly through an approved provider (never without explicit per-message user approval).
3. **Semantic Search & Ranking Improvements:** Embedding-based job similarity layered on top of deterministic hard filters and transparent explanations.

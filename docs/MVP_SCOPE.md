# MVP Scope — JobPilot AI (First Release)

## 1. MVP Goal

Deliver a **complete, safe, multi-user web application** that a beginner developer can build, run locally, and demonstrate end-to-end—without complex distributed infrastructure, unauthorized scraping, or risky third-party integrations.

At the end of the MVP, two different users can register independently, upload resumes, review their verified profiles, set preferences, discover/add jobs, see transparent match explanations, generate and verify truthful application drafts, track applications and recruiter contacts, manage follow-up reminders, inspect/pause automation logs, and export or delete their data.

---

## 2. What Is Included in MVP (With Beginner-Friendly Scoping)

| # | Area | MVP Scope | How Kept Beginner-Friendly |
| :--- | :--- | :--- | :--- |
| 1 | **Landing & Auth** | Public landing page, email/password registration, login, logout, and password reset. | Standard server-rendered or single-framework session/cookie auth; password reset can use a single transactional email provider or local console-link mode in dev until SMTP/email service is approved. |
| 2 | **Resume & Profile** | Upload PDF/DOCX/TXT resume -> extract text -> parse into editable profile (Verified Profile) + upload history. | Simple text extraction + single structured parse call; user edits fields directly in standard forms to confirm accuracy. |
| 3 | **Preferences & Hard Filters** | Target roles, work mode (remote/hybrid/onsite), location, min salary, experience level, excluded companies/keywords. | Evaluated deterministically in application code before/alongside matching—no complex rule engine needed. |
| 4 | **Job Discovery** | **Manual job entry** (URL/text paste) + **1 permitted structured source** (e.g., user-selected Greenhouse/Lever public board URLs if confirmed permitted, or Adzuna API if approved). | Synchronous "Fetch Now" button with simple rate limiting rather than 24/7 distributed crawlers. |
| 5 | **Duplicate Detection & Matching** | Canonical URL + normalized `(company, title, location)` duplicate check; match score + matched skills + missing qualifications + plain-English explanation. | Combines deterministic keyword/filter checks with one structured AI/rule evaluation call per job. |
| 6 | **Tailored Drafts** | Generate tailored resume summary, cover letter draft, and application-question Q&A draft for a saved job. | Plain-text / Markdown editor with copy-to-clipboard and `.txt`/`.md` download (no complex PDF layout engine required yet). |
| 7 | **Claims Verification** | Automated verification pass checking draft claims against the user's Verified Profile, highlighting unsupported/missing claims and requiring user review before marking "Ready". | Uses structured JSON extraction of claims compared against profile skills/companies/titles/dates; visual warning list in the draft editor. |
| 8 | **Application Tracking** | Status pipeline (`Saved` -> `Drafting` -> `Ready to Apply` -> `Applied` -> `Interviewing` -> `Offer`/`Rejected`/`Withdrawn`), dates, notes, and filters. | Clean relational table and list/board view without complex sub-workflows. |
| 9 | **Recruiter Contacts & Outreach** | Manual recruiter contact CRUD (never AI-guessed) + outreach message drafts with explicit **User Approval** toggle before copy/use. | Manual copy-and-send workflow; avoids OAuth email-sending permissions and spam risk. |
| 10 | **Follow-Up Reminders** | Create due-date reminders tied to applications/contacts; view Due/Overdue/Upcoming list and mark complete or snooze. | In-app reminder badges and dashboard widget instead of external push/email cron infrastructure. |
| 11 | **Dashboard & Analytics** | Summary cards (jobs saved, applications by status, interviews, due reminders, recent activity/failures). | Simple SQL aggregate queries—no heavy BI charting library required. |
| 12 | **Activity Logs, Approvals, Retry & Pause** | Per-user Activity Log showing AI/import actions, approval status, **Retry** button for failed operations, and a global per-user **Pause Automation** switch. | Database-backed activity table + synchronous/simple background task wrapper rather than Redis/Celery/Kafka. |
| 13 | **Privacy, Export & Deletion** | Privacy settings page (AI consent toggle, data summary), JSON (+ CSV for tracker) data export, and permanent cascade account deletion. | Standard backend endpoints streaming JSON/CSV and deleting user-owned DB rows + uploaded files. |

---

## 3. Explicitly Deferred Features (Not Dropped—Scheduled for Later)

Every deferred requirement remains part of the product roadmap and is postponed solely to keep the MVP safe, verifiable, and achievable for a beginner:

| Deferred Feature | Target Phase | Why Deferred from MVP |
| :--- | :--- | :--- |
| **Email Analysis (Manual Paste)** | Phase 2 | Not required for core search-to-apply tracking; keeping MVP focused on job discovery, verification, and tracking prevents scope creep. |
| **Gmail Read-Only OAuth Integration** | Phase 3 | Requires Google Cloud OAuth verification for restricted Gmail scopes, security assessment review, token encryption/refresh flows, and email thread noise handling. |
| **Multi-Source Background Polling & Queues** | Phase 2 | Periodic multi-board schedulers, distributed job queues, and exponential backoff workers add operational complexity; MVP uses on-demand discovery + manual retry. |
| **Formatted PDF/DOCX Tailored Resume Export** | Phase 2 | Template layout rendering (HTML-to-PDF or DOCX generation) can be brittle; MVP validates truthful content first via copy/Markdown/text export. |
| **Outbound Email Sending / Digest Notifications** | Phase 2 | Sending real emails requires verified domain/SMTP setup, bounce/deliverability handling, and extra abuse controls. |
| **OAuth Login (Google/GitHub) & MFA** | Phase 2 | Email/password with strong hashing and reset tokens covers multi-user auth cleanly; social login and TOTP can be added cleanly afterward. |
| **Semantic Embedding Search & Funnel Charts** | Phase 2 | Vector databases/indexes and time-series analytics are valuable once users accumulate dozens of jobs and applications, not on day one. |

---

## 4. MVP Demonstration Walkthrough (Definition of Done)

The MVP is complete when a beginner developer can demonstrate all of the following steps locally in a single walkthrough:

1. **Multi-User Isolation:** Register User A and User B; confirm neither can view or access the other's jobs, resumes, applications, or logs.
2. **Profile & Preferences:** User A uploads a sample resume, edits the parsed Verified Profile, and saves hard filters (e.g., Remote only, exclude Company X).
3. **Job Discovery & Dedup:** User A imports jobs from the approved source (and/or adds two jobs manually, including one duplicate and one excluded-company job); duplicate is flagged and hard filter explains why Company X failed.
4. **Transparent Match:** User A views a job match card showing matched skills, missing qualifications, and reasoning.
5. **Truthful Draft + Claims Verification:** User A generates a cover letter and application answer; the Claims Verifier flags any claim not grounded in User A's profile (tested with a deliberate negative test case), and User A edits/approves the draft.
6. **Track & Follow-Up:** User A marks the job `Applied`, adds a manually entered recruiter contact, generates and approves an outreach draft, and sets a 7-day follow-up reminder visible on the Dashboard.
7. **Audit, Retry & Pause:** User A opens the Activity Log, verifies all AI/import actions are recorded, pauses automation (confirming AI/fetch actions are blocked while paused), and retries a simulated failed task.
8. **Export & Delete:** User A downloads their JSON data export and deletes User B's test account, verifying all of User B's records and files are removed.

---

## 5. MVP Decisions Pending Approval

1. Which **single automated job source** will be used in MVP (e.g., user-configured Greenhouse/Lever public company board URLs vs. Adzuna API after verifying terms)?
2. Which **AI provider** will power parsing, matching, drafting, and claims verification (and will a mock/local fallback be supported for offline testing)?
3. How should **password reset emails** behave in initial local development (console/log reset link vs. integrating a transactional email provider immediately)?

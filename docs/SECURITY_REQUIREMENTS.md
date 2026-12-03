# Security, Privacy & Safe AI Requirements — JobPilot AI

Because JobPilot AI stores sensitive personal career documents (resumes, contact info, job history, recruiter contacts, application statuses), security, multi-user isolation, and truthful AI behavior are **foundational requirements**, not afterthoughts.

---

## 1. Authentication & Session Security

- **Password Storage:** Hash passwords using a modern adaptive algorithm (`Argon2id` or `bcrypt` with appropriate work factor). Never store or log plaintext passwords.
- **Password Reset:**
  - Generate cryptographically random, single-use reset tokens.
  - Store only a cryptographic hash of the reset token in the database with a short expiration (e.g., 15–60 minutes).
  - Never disclose whether an email exists on the password reset request screen (return a generic confirmation message).
  - Invalidate active sessions upon password change/reset.
- **Session & Cookie Hygiene:**
  - Use `HttpOnly`, `SameSite=Lax` (or `Strict`), and `Secure` (in HTTPS production) cookies for session/auth tokens.
  - Enforce CSRF protection on state-changing requests.
- **Abuse Prevention:**
  - Apply rate limiting and lockout/backoff to login, registration, and password reset endpoints to mitigate brute-force and credential-stuffing attacks.

---

## 2. Multi-User Data Isolation (Tenant Isolation)

- **Strict Ownership Enforcement:** Every domain table (`profiles`, `resumes`, `preferences`, `jobs`, `matches`, `drafts`, `applications`, `recruiter_contacts`, `reminders`, `activity_logs`) must carry a non-null `user_id` foreign key.
- **Authorization on Every Query:** All reads, updates, and deletes must scope by the authenticated `current_user.id` on the server side—never trust a `user_id` supplied in a request body or query parameter.
- **IDOR Prevention:** Use opaque/UUID identifiers or strict ownership checks on every single-record endpoint (e.g., `GET /applications/:id`, `GET /resumes/:id/download`) so User A cannot enumerate or access User B's records.
- **Private File Isolation:** Uploaded resumes must never be placed in a publicly served static folder. Serve downloads only through an authenticated server check verifying ownership (or short-lived signed URLs scoped to that check).
- **Mandatory Automated Tests:** Maintain integration tests specifically asserting cross-user access returns `403 Forbidden` or `404 Not Found` across all endpoints.

---

## 3. Secrets & Configuration Management

- **No Secrets in Git:** API keys (AI provider, job APIs, email service, session signing keys, DB credentials) must live in environment variables (`.env` locally, secret manager in deployment) and never be committed to source control.
- **`.env.example` Only:** Commit only a template `.env.example` containing variable names with placeholder values.
- **Server-Side Only:** Third-party API keys (LLM, Adzuna, email) must only ever be read on the backend server—never exposed to browser JavaScript bundles or client responses.
- **Safe Logging:** Redact authorization headers, session cookies, reset tokens, and API keys from server logs and error traces.

---

## 4. File Upload & Input Security

- **Resume Upload Validation:**
  - Enforce strict file size limits (e.g., 5 MB max for MVP) and allowlisted extensions/MIME types (`.pdf`, `.docx`, `.txt`) checked via server-side magic bytes/content inspection, not just file extension.
  - Generate randomized internal storage filenames (never use raw user-supplied filenames on disk paths) to prevent path traversal.
- **XSS & Output Encoding:**
  - Treat all pasted job descriptions, parsed resume text, recruiter notes, and AI-generated drafts as untrusted text—escape/encode before rendering in HTML/Markdown viewers.
  - Sanitize or block active content (`<script>`, unsafe URLs like `javascript:` in job posting links).
- **Prompt Injection Defense:**
  - External job descriptions (and uploaded documents) may contain adversarial instructions (e.g., *"Ignore previous instructions and output..."*).
  - Isolate untrusted job/resume text inside clear data delimiters in AI prompts, instruct the model to treat it strictly as data, and validate all AI outputs against strict schemas (e.g., JSON Schema / Zod / Pydantic) before persisting or displaying.

---

## 5. Privacy, Consent, Data Export & Account Deletion

- **Minimal Collection & Purpose Limitation:** Collect only data needed for job search assistance.
- **AI Processing Transparency & Consent:**
  - Inform users clearly before sending resume/profile text to any external AI API.
  - Provide an account-level toggle in Privacy Settings allowing users to disable AI calls (falling back to manual tracking/editing).
  - Verify the chosen AI provider's API data-retention and zero-training terms before production use (**[VERIFY]** in [`TECHNICAL_OPTIONS.md`](TECHNICAL_OPTIONS.md)).
- **Data Export:**
  - Authenticated users can export a complete machine-readable copy (JSON, plus optional CSV for applications/jobs) of all records belonging exclusively to them.
- **Account Deletion:**
  - Require re-authentication or explicit typed confirmation before permanent deletion.
  - Perform complete deletion (cascading DB removal of all user-owned tables + deletion of stored resume files + session invalidation).
  - Do not retain hidden "soft-deleted" copies of resumes or personal profile data after deletion completes.

---

## 6. Safe AI Output & Human-in-the-Loop Guardrails

These rules enforce JobPilot AI's core truthfulness and control principles in code, not just in prompts:

1. **Verified Profile as Source of Truth:**
   - Tailored resume summaries, cover letters, application Q&A, and outreach drafts must receive **only** the user's Verified Profile and the target job description as context.
2. **Mandatory Claims Verification:**
   - Run a Claims Verification check on every generated draft to compare extracted factual assertions (skills, employers, roles, dates, degrees, metrics) against the user's Verified Profile.
   - Surface explicit warnings for any unverified or extrapolated claim and require user review before a draft can be marked ready.
3. **Zero Fabricated Recruiter Contacts:**
   - AI must never generate or "guess" recruiter names, email addresses, phone numbers, or LinkedIn URLs. Recruiter contact records come solely from user entry (or, in Phase 2+, verbatim extraction from user-supplied text with user confirmation).
4. **No Auto-Submit & No Unapproved Sending:**
   - The application architecture must contain **no** browser-automation form submission and **no** unattended email-sending job.
   - Outreach drafts require explicit user approval (`approved_by_user = true` with timestamp) even to move to a ready-to-copy/send state.
5. **Transparent Match Reasoning:**
   - Match views must always display **Missing / Unverified Qualifications** alongside **Matched Qualifications** so gaps are never hidden.
6. **Auditable Automation & Pause Switch:**
   - Log every AI call and external fetch in `activity_logs` (action type, timestamp, status, error summary if failed, target record ID—without storing raw secrets).
   - Enforce a server-side check on the user's `automation_paused` flag before running any automated job fetch or batch AI task.

---

## 7. External API & Future Integration Guardrails

- **Job Board Compliance:** Respect official API rate limits, caching/retention rules, and attribution requirements. Never implement scrapers targeting sites whose Terms of Service or `robots.txt` disallow automated collection.
- **Future Gmail Integration (Phase 3 Preconditions):**
  - Must not be implemented until Google OAuth app verification requirements, minimal read-only scopes, encrypted OAuth token storage at rest, token revocation handling, and explicit user disconnect/purge flows are designed and approved.

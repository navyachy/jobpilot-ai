# JobPilot AI — Product Requirements

**Status:** Product requirements; features are not implied to be implemented.
**Last updated:** 3 December 2026

## 1. Product purpose

JobPilot AI is a multi-user job-search and application workspace. It helps a job seeker organise opportunities, judge fit, prepare accurate application materials, track progress, and manage follow-ups.

It does not guarantee interviews, recruiter replies, or offers. It does not submit applications or send messages without explicit user approval.

## 2. Users and personalisation

Each user has an independent profile, preferences, resumes, jobs, applications, contacts, settings, and activity history. One user's data must never be exposed to another user.

## 3. Account and onboarding

- Email sign-up/login through Supabase Auth.
- Google sign-in is deferred.
- Password reset through Supabase Auth.
- Landing page explains what the product does and does not do.
- User records are initialised idempotently after successful authentication.
- Account deletion and data export are available in settings once implemented.
- Account state is checked on every protected request.

## 4. Resume and verified profile

- Upload PDF, DOCX, or TXT within the configured size limit.
- Keep up to three active resume versions.
- Users can set a primary resume, replace a version, or delete it.
- Parse supported documents to suggest profile fields.
- Users review and correct extracted data before it becomes verified profile information.
- Resume text and verified profile facts are distinct records/concepts.
- Ask only for relevant information not present in the resume, such as salary expectations or notice period.
- Scanned-document OCR is deferred.
- Upload processing must satisfy the security limits in `SECURITY_REQUIREMENTS.md`.

## 5. Job preferences

Users can set and edit:
- target job titles;
- industries;
- locations;
- remote/hybrid/onsite preference;
- minimum salary;
- excluded titles, companies, and keywords;
- acceptable experience-gap preference;
- minimum match-quality threshold;
- daily job review cap.

Users can preview how preference changes affect results. Preference changes must not silently delete saved jobs or applications.

## 6. Job discovery and records

### MVP
- Manual job entry only.
- User may paste a job description and optionally provide a URL and source.
- Users may enter information they are permitted to use.
- No automatic fetching or scraping in MVP.
- Deduplicate likely duplicate listings and flag them for review; do not silently merge records.

### Deferred
- Permitted company career-board integrations (for example, Greenhouse, Lever, Ashby) and a suitable job API such as Adzuna, subject to current terms, access, pricing, and technical verification.
- Company watchlists.
- Job-alert email ingestion.

Do not scrape LinkedIn, Naukri, Indeed, or other platforms without explicit legal/contractual approval.

A discovered job and an application are different records. Adding or saving a job does not mean the user has applied.

## 7. Matching and assessment

Keep three assessments separate:

1. **Eligibility:** Does the job pass hard user requirements such as location, salary floor, excluded terms, and other configured rules?
2. **Suitability:** How closely does the user's verified profile match the role's responsibilities and requirements?
3. **Opportunity quality:** What evidence exists about source credibility, freshness, and listing quality?

Hard filters must work deterministically without external AI. AI may assist with suitability explanations after consent is enabled. Opportunity quality may be unknown, particularly for manually entered jobs. Never invent a value when evidence is unavailable.

Show:
- fit label and score where justified;
- reasons for the assessment;
- missing or weaker skills;
- experience-gap concerns;
- posting age/source signals when known;
- unknowns and confidence limitations.

## 8. Job detail and decisions

Show the full stored description, original URL if supplied, and source. Users can save, reject with an optional reason, or prepare an application. Warn when an application already exists for the same opportunity, but do not merge unrelated records automatically.

## 9. Application preparation

For a selected job, prepare drafts such as:
- tailored resume summary;
- cover letter;
- answers to likely application questions.

Every generated factual claim must be traceable to evidence in the user's verified profile or explicitly marked as a suggestion requiring user input. A user clicking acknowledge does not turn an unsupported claim into a fact.

The product never submits an application. Document export to Word/PDF is planned for a later MVP stage.

## 10. Application tracking

Track:
- company and role;
- job link/source;
- application date;
- resume version used;
- status;
- notes;
- next follow-up date.

Statuses may include Discovered, Saved, Preparing, Applied, Assessment, Interview, Offer, Rejected, and Withdrawn. Status changes should record who/what made the change and when. Application records remain distinct from job records.

A board/drag-and-drop view is a later enhancement.

## 11. Email and recruiter outreach

### MVP direction
- User may paste an email for classification and suggested response.
- Draft cold email or LinkedIn message for a specific job/contact.
- Record the source of contact information.
- Never guess email addresses.
- Never send messages automatically.

### Deferred
- Gmail read-only OAuth integration to identify interview invites, rejections, information requests, linked threads, and unanswered conversations.
- Gmail integration must not send messages without explicit approval.

## 12. Follow-ups and reminders

- Suggest reminders after application.
- Prepare a message draft for user review.
- User controls reminder intervals and maximum follow-ups.
- Stop reminders when a reply or rejection is recorded.
- Until email integration exists, users must manually update reply/status information to stop reminders.
- Interpret reminders in the user's configured timezone.

## 13. Dashboard and analytics

Dashboard may show:
- today's action list;
- counts by application stage;
- strongest new matches;
- applications awaiting response;
- weekly activity metrics.

Analytics may include applications per week, reply rate, interview rate, source performance, job-type results, and resume-version results. Show “not enough data yet” when sample size is insufficient. Never fabricate percentages or insights.

## 14. Settings, privacy, and control

- Manage account and notifications.
- View and revoke AI consent.
- Disconnect integrations.
- Download user data.
- Delete account and associated data.
- Show whether data is sent to an external AI provider.
- Provide a pause-all-automation control before background automation is enabled.

## 15. Audit and trust

- Log consequential automated actions and their outcomes.
- Logs must not contain secrets, full resumes, or unnecessary PII.
- Prefer append-only event history.
- Failed tasks are visible and retryable.
- No fabricated job listings, qualifications, contacts, application statuses, or outcomes.
- Every consequential action requires user approval unless the owner explicitly approves a narrow, reversible automation.

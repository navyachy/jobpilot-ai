# JobPilot AI — MVP Scope

**Status:** Scope baseline; staged delivery.
**Last updated:** 3 December 2026

## 1. MVP objective

Deliver a useful, safe multi-user job-search workspace that can accept jobs manually, compare them with a reviewed candidate profile, and track real applications. Build a working product rather than a visual-only demo.

The full MVP is not one giant release. Deliver a first usable vertical slice, then add AI-assisted capabilities behind explicit privacy and security gates.

## 2. First usable vertical slice

The first usable stage includes:
1. Supabase Auth integration and protected API access.
2. Database-level user isolation, tested using the actual restricted runtime role.
3. Idempotent user initialisation.
4. Basic profile and job-preference management.
5. Manual job entry.
6. Deterministic hard filtering and basic non-AI comparison.
7. Save/reject job decisions.
8. Basic application tracking with job/application separation.

This stage must work without any external AI provider.

## 3. Later MVP stages

After the first usable stage:
- private resume upload and parsing after Storage access design and tests;
- verified profile review and up to three resume versions;
- AI-assisted suitability explanations using Mock mode first;
- evidence-grounded application drafts;
- consent and pause controls before any AI task;
- basic reminders and action dashboard;
- activity history and basic analytics;
- export to Word/PDF when implementation and testing justify it.

## 4. Included scope

### Authentication and user separation
- Supabase email authentication.
- Protected FastAPI endpoints.
- User data isolation at database and API layers.
- Account-state checks.
- User initialisation.

### Profile and preferences
- Basic profile fields.
- Target titles, locations, work mode, salary floor, exclusions, experience-gap preference, match threshold, daily cap.
- Editable preferences and preview of effects.

### Jobs
- Manual entry only.
- Store source, URL if supplied, and description.
- Duplicate detection/flagging.
- Deterministic eligibility filters.
- Suitability and opportunity quality represented separately; unknown remains unknown.

### Applications
- Separate job and application entities.
- Basic status, date, resume version reference when available, notes, follow-up date.
- Status-change audit events.

## 5. Explicitly excluded from MVP

- Automatic scraping or crawling of job platforms.
- LinkedIn, Naukri, Indeed scraping.
- Automatic application submission.
- Automatic email or LinkedIn message sending.
- Gmail integration.
- Google sign-in unless separately approved.
- Live AI provider until provider comparison and consent controls are complete.
- OCR for scanned resumes.
- Complex analytics, predictive success claims, or automated recruiter discovery.
- Drag-and-drop application board if it delays core reliability.

## 6. Required safety and security gates

### Before authenticated user data
- Inspect Supabase JWT signing setup.
- Approve JWT verification implementation.
- Create restricted `jobpilot_app` role.
- Create reviewed migrations.
- Implement RLS and relational ownership constraints.
- Audit Data API grants/default privileges.
- Pass database isolation tests for reads and writes.
- Approve browser session storage and CSP approach.

### Before resume upload
- Approve private Storage access method.
- Test cross-user object access denial.
- Enforce file validation, parser limits, timeouts, and safe cleanup.
- Confirm export/deletion behaviour.

### Before any external AI task
- AI consent defaults off.
- Consent is checked immediately before transmission.
- Queued tasks respect consent revocation.
- Pause-all-automation is enforced server-side.
- Prompt injection protections and evidence checks are tested.
- Mock mode must still exercise the same consent and validation gates.

## 7. Acceptance criteria

The first usable slice is not complete until:
- two test users can register and use the system independently;
- neither user can read, create under, modify, or delete the other's data;
- forged owner IDs and cross-user foreign keys are rejected;
- missing transaction identity fails closed;
- identity cannot leak across pooled connections;
- Data API cannot expose private app tables;
- manual jobs can be added and deterministically filtered;
- saving a job does not create an application;
- application status changes are recorded;
- tests and production frontend build pass.

## 8. Product quality rules

- Flag likely duplicates; do not auto-merge.
- Do not invent missing data.
- Do not represent unknown opportunity quality as a score.
- Do not claim that all AI-generated claims are true merely because output matches a schema.
- Provide evidence references for generated factual claims.
- Use “not enough data yet” for weak analytics samples.
- Do not claim guaranteed job-search outcomes.

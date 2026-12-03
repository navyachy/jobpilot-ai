# JobPilot AI — Development Roadmap

**Status:** Directional roadmap. Descriptive milestone names are used to avoid silently changing previously discussed numbering.
**Last updated:** 3 December 2026

## Foundation — Application Skeleton

**Status: Complete**

Delivered:
- Next.js + TypeScript frontend skeleton.
- FastAPI backend skeleton.
- Frontend-to-backend health check.
- Environment templates and repository structure.
- Basic backend test.
- Frontend build and type-check verification.
- Private GitHub checkpoint pushed.

No authentication, database schema, RLS, or product features are included in this milestone.

## Security Foundation — Authentication and Multi-User Isolation

**Status: Pending**

Sequence:
1. Read-only Supabase inspection.
2. Owner-approved JWT, DB role, RLS, Data API, session, and Storage design.
3. SQL migrations and restricted runtime role.
4. Database-level isolation and privilege tests.
5. FastAPI JWT validation and transaction identity.
6. Frontend Auth flows and session/CSP implementation.
7. End-to-end tests with multiple users.

Account-state checks must run on every protected request. Pending deletion blocks existing sessions/tokens as well as new access. User initialization should be idempotent and backend-driven unless a different design is explicitly approved.

## Product Milestone — First Usable Job Search Workspace

After the security foundation:
- profile/settings initialisation;
- editable job preferences;
- manual job entry;
- duplicate flagging without automatic merge;
- deterministic eligibility filters;
- separate suitability and opportunity-quality concepts;
- save/reject job actions;
- separate application records and tracking;
- activity events added alongside consequential operations.

This first usable slice must not depend on external AI.

## Product Milestone — Resume and Verified Profile

- private Storage access designed and tested before upload;
- upload PDF, DOCX, TXT within limits;
- parse and propose profile fields;
- user review/correction;
- up to three active resume versions;
- safe parsing, timeouts, resource limits, and cleanup;
- OCR deferred.

## Product Milestone — AI-Assisted Matching and Preparation

- Mock AI adapter first;
- external AI consent defaults off;
- consent checked immediately before transmission and for queued tasks;
- pause-all-automation enforced server-side;
- evidence-grounded fit explanations;
- missing-skill and experience-gap warnings;
- draft resume summary, cover letter, and application answers;
- claim-level evidence review;
- no automatic application submission.

Live provider selection remains unresolved until quality, privacy, retention, cost, and commercial terms are verified.

## Product Milestone — Dashboard, Reminders, and Analytics

- today/action list;
- application pipeline counts;
- best new matches;
- awaiting-response list;
- user-timezone reminders;
- append-only activity history;
- simple weekly metrics;
- “not enough data yet” when evidence is insufficient.

Until Gmail is integrated, users must manually record replies/rejections so reminders can stop.

## Phase 2 — Permitted Job Discovery Integrations

Potential sources:
- Greenhouse;
- Lever;
- Ashby;
- Adzuna or another suitable job API;
- selected company career boards.

Each integration requires current verification of API availability, terms, pricing, rate limits, attribution, and data-use rights. No scraping of LinkedIn, Naukri, or Indeed is planned.

## Phase 3 — Gmail Read-Only Integration

- OAuth with minimum scopes;
- identify relevant threads;
- classify interview/rejection/information-request emails;
- link messages to applications;
- surface unanswered threads;
- never send email without explicit user approval.

## Ongoing quality and business validation

At each stage:
- test with realistic but synthetic data first;
- measure whether users find relevant opportunities faster;
- verify every automation's failure and retry behaviour;
- track actual costs;
- obtain feedback from real job seekers;
- avoid claiming improved hiring outcomes without evidence.

## Roadmap governance

This roadmap is directional. `DECISIONS.md` remains authoritative. Any material scope or architecture change requires owner approval and updates to all affected documents.

# JobPilot AI — Technical Options and Research Record

> **Historical/reference document.** This file records options considered and the current resolution. It is not an independent authority over `DECISIONS.md`.

**Last updated:** 3 December 2026

## 1. Purpose

Preserve the reasoning behind technology choices and identify options that still need verification. Do not treat an option listed here as selected unless the decision register says it is approved.

## 2. Current approved stack

| Area | Current direction | Status |
|---|---|---|
| Frontend | Next.js + TypeScript | Approved |
| Backend | Python + FastAPI | Approved |
| Database | Supabase PostgreSQL | Approved |
| Authentication | Supabase Auth | Approved |
| ORM/database access | SQLAlchemy + psycopg | Approved |
| Migrations | Supabase CLI SQL migrations | Approved |
| AI | Mock provider initially | Approved |
| Live AI provider | Compare before selecting | Unresolved |
| Job discovery | Manual entry in MVP | Approved |
| Architecture | Modular monolith, monorepo | Approved |

## 3. Frontend options

Next.js + TypeScript was selected for a structured web application, component ecosystem, and a clear separation from the Python backend.

Other frameworks may be technically viable, but switching without a demonstrated need would create migration work without improving the current milestone.

## 4. Backend options

FastAPI was selected for a Python API with type-aware request validation and a straightforward integration path with Python document-processing and AI libraries.

Keep business logic in modules rather than concentrating it in route handlers.

## 5. Database and authentication options

Supabase provides managed PostgreSQL and Auth. SQLAlchemy + psycopg is the approved primary database layer for FastAPI. Supabase CLI SQL migrations are the sole schema migration source of truth.

The application must not connect as PostgreSQL `postgres` for normal user requests. The runtime role and RLS design are still to be implemented and tested.

The browser should call FastAPI for private application data. Supabase Data API remains enabled initially, but its grants and exposure must be audited and restricted.

## 6. AI provider options

Mock mode is the approved initial approach. It enables workflow development and deterministic tests without transmitting real resumes to an external model.

A live provider comparison must use synthetic resumes and job descriptions initially. Compare:
- extraction and matching quality;
- factual reliability and claim traceability;
- latency and reliability;
- pricing and rate limits;
- data retention and training use;
- privacy controls and regional processing;
- commercial-use terms.

Do not send real CVs through a free tier unless its current terms and data handling have been specifically reviewed and approved. Do not assume provider terms remain unchanged.

## 7. Job discovery options

Manual entry is approved for MVP. It allows users to enter jobs from any source without relying on an external job API.

Potential later integrations include permitted company career boards and APIs such as Greenhouse, Lever, Ashby, and Adzuna. Verify current terms, availability, rate limits, pricing, and permitted use before implementation.

No scraping of LinkedIn, Naukri, or Indeed is planned.

## 8. Database connection options still to inspect

- **Direct connection:** may be preferable for persistent connections, but network IPv4/IPv6 compatibility must be checked.
- **Session pooler:** may support environments that cannot use IPv6 direct connections; verify transaction/session behaviour.
- **Transaction pooler:** can suit serverless/short-lived clients but may have session-state and prepared-statement constraints.

Choose only after inspecting the Supabase project's actual connection information and the deployment environment. Do not paste database passwords into chat.

## 9. Runtime versions

Milestone 1 was tested with Python 3.13.16 and Node.js 26.14.0. These are historical tested versions, not a declared support policy. Confirm current upstream support and compatibility before changing versions. Do not state that a version is LTS unless verified at the time of the decision.

## 10. Historical decisions and current resolution

Earlier planning material contained open questions about:
- frontend/backend stack;
- Supabase project creation;
- database access layer;
- migration system;
- AI provider;
- job-source integrations.

The current approved choices are recorded in `DECISIONS.md`. Open security and operational choices remain unresolved there. This document should be updated when a material option is selected or rejected.

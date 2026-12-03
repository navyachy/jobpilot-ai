# JobPilot AI

**JobPilot AI** is a multi-user, AI-assisted job search and application workspace designed to help job seekers discover relevant roles, understand how truthfully and closely they match, prepare verified application materials, track applications, and manage recruiter outreach and follow-ups.

> **Project Status:** Milestone 1 complete: Next.js frontend and FastAPI backend initialized and communicating successfully.

---

## Core Product Principles

JobPilot AI is built around strict user-trust, accuracy, and compliance boundaries:

1. **Zero Fabrication:** Never invent qualifications, skills, work history, metrics, or recruiter contact details.
2. **Human-in-the-Loop Applications:** Never automatically submit job applications on a user's behalf.
3. **Approval-Gated Outreach:** Never send emails or messages without explicit user review and approval.
4. **Transparent Matching:** Clearly explain *why* a job matches and highlight missing qualifications or gaps.
5. **Respectful Discovery:** Honor job-board APIs, terms of service, rate limits, and access restrictions; never scrape disallowed sources.
6. **Strict Multi-User Isolation:** Every user's profile, resumes, preferences, jobs, applications, contacts, and logs are strictly isolated from other users.
7. **User Data Ownership:** Provide straightforward data export and complete account deletion.
8. **Visible & Auditable Automation:** Log automated or AI-assisted actions with clear status, retry options, and pause controls.

---

## Documentation Index

| Document | Purpose |
| :--- | :--- |
| [Product Requirements](docs/PRODUCT_REQUIREMENTS.md) | Complete functional and non-functional requirements across MVP and later phases |
| [MVP Scope](docs/MVP_SCOPE.md) | Realistic, beginner-friendly first release scope and explicit deferrals |
| [Technical Options](docs/TECHNICAL_OPTIONS.md) | Candidate tech stack options, trade-offs, and licensing/cost questions to verify |
| [Development Roadmap](docs/DEVELOPMENT_ROADMAP.md) | Dependency-ordered build milestones from setup through post-MVP phases |
| [Security Requirements](docs/SECURITY_REQUIREMENTS.md) | Authentication, data isolation, secrets, privacy, and safe AI output rules |

---

## Setup Placeholder

> **Note:** Application code, package managers, environment configuration, and database schemas have not been created yet. Setup instructions will be added once the technical stack decisions in [`docs/TECHNICAL_OPTIONS.md`](docs/TECHNICAL_OPTIONS.md) are reviewed and approved.

### Planned Local Setup Flow (To Be Finalized)

1. Choose and approve the application stack (framework, database, auth, AI provider, job sources).
2. Initialize the repository structure and dependency manifest.
3. Configure local environment variables (`.env.example` -> `.env`, never committed).
4. Initialize database migrations and seed/development configuration.
5. Start the local development server and verify health/auth checks.

---

## Decisions Pending Approval

Before writing application code, the project owner needs to confirm the open architecture, API, licensing, and provider choices listed in [`docs/TECHNICAL_OPTIONS.md`](docs/TECHNICAL_OPTIONS.md) and [`docs/MVP_SCOPE.md`](docs/MVP_SCOPE.md).

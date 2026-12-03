# Technical Options & Open Questions — JobPilot AI

> **Important Note:** No packages have been installed and no paid or free-tier APIs have been assumed. All external service costs, rate limits, data retention policies, and commercial licensing terms marked **[VERIFY]** must be checked and approved before implementation begins.

---

## 1. Architecture Approach (Beginner-Friendly First)

### Option A: Modular Monolith (Recommended Starting Shape)
A single repository and single deployable web application (or a tightly paired frontend + backend API) backed by one relational database.
- **Advantages:** Simple local setup, single database schema, straightforward debugging, no distributed systems overhead, easy to split later if needed.
- **Disadvantages:** Long-running AI/fetch tasks run in the same process unless moved to a lightweight background task runner later.

### Option B: Separate Frontend SPA + Backend API + Separate Worker Service
- **Advantages:** Clean separation between UI and API; independent scaling for background workers.
- **Disadvantages:** Extra deployment, CORS, auth token plumbing, and environment coordination overhead for a beginner MVP.

---

## 2. Application Stack Options

### Option 1: Next.js (Full-Stack TypeScript) + Relational DB (PostgreSQL / SQLite in Dev)
- **Advantages:**
  - Single language (TypeScript) across UI, API routes/Server Actions, and validation (`zod`).
  - Rich ecosystem for auth, form handling, and UI components.
  - Easy deployment options for solo developers.
- **Disadvantages:**
  - Mixing server and client code in Next.js App Router can confuse beginners (risk of leaking server secrets if not disciplined).
  - Resume parsing libraries (especially PDF/DOCX extraction) are slightly less mature in Node.js than in Python.
- **Questions to Verify:**
  - Hosting platform limits (timeouts on serverless functions for LLM calls—e.g., 10s–60s limits) **[VERIFY]**.

### Option 2: Python Backend (FastAPI or Django) + Simple Frontend (Django Templates / HTMX, or React/Next.js)
- **Advantages:**
  - **Django** includes built-in authentication, password reset, admin/ORM, CSRF protection, and migrations out of the box—very beginner-friendly and secure by default.
  - **Python** has strong, mature libraries for PDF/DOCX text extraction (`pypdf`/`pdfplumber`, `python-docx`) and structured AI/NLP workflows.
  - FastAPI gives clean typed APIs if paired with a separate frontend.
- **Disadvantages:**
  - Django templates + HTMX feel less "SPA-like" than React unless paired with a JS frontend (which adds two build pipelines).
  - FastAPI requires assembling auth, migrations, and session handling manually compared to Django.
- **Questions to Verify:**
  - Preferred team/developer familiarity (Python vs. TypeScript/JavaScript) **[VERIFY]**.
  - Hosting choice and whether Python web processes + storage fit budget **[VERIFY]**.

### Option 3: Supabase / Managed BaaS + Frontend Framework
- **Advantages:**
  - Built-in auth, password reset, PostgreSQL Row-Level Security (RLS), and file storage reduce boilerplate.
- **Disadvantages:**
  - Vendor lock-in and learning curve around RLS policies + edge functions.
  - Free-tier limits (e.g., paused inactive projects, storage/egress quotas) can surprise beginners **[VERIFY]**.
- **Questions to Verify:**
  - Current free/paid tier limits, project pausing behavior, and compliance terms for storing user resumes **[VERIFY]**.

---

## 3. Database & File Storage Options

### Database
| Option | Advantages | Disadvantages | Questions to Verify |
| :--- | :--- | :--- | :--- |
| **PostgreSQL** | Strong multi-user isolation patterns, JSONB support (great for parsed resumes & activity logs), reliable migrations, production-ready. | Requires running a DB locally (Docker or local install) or using a hosted instance. | Managed Postgres free/starter tier limits and backup policies **[VERIFY]**. |
| **SQLite (Dev Only)** | Zero setup—single local file; great for early local prototyping. | Not suitable for multi-instance production hosting or concurrent write-heavy background jobs; ephemeral disks on many cloud hosts wipe SQLite files. | Only use in local dev if migration path to PostgreSQL is kept clean (via ORM). |

### Resume File Storage
| Option | Advantages | Disadvantages | Questions to Verify |
| :--- | :--- | :--- | :--- |
| **Local Disk (Dev Only)** | Zero external accounts needed to start building. | Lost on ephemeral cloud containers; cannot be shared across instances. | Acceptable only for local development/demo; not production. |
| **Object Storage (S3 / Cloudflare R2 / GCS)** | Durable, supports private signed access, straightforward deletion on account removal. | Requires bucket setup, IAM/access keys, and lifecycle rules. | Pricing, egress fees, and free-tier eligibility **[VERIFY]**. |

---

## 4. AI Provider & Model Options (Parsing, Matching, Drafting, Verification)

> **Critical Policy Check:** Because users upload personal resumes (PII), the chosen AI provider's **data retention, zero-training guarantees, and API terms of service** must be verified before sending real user data.

| Option | Advantages | Disadvantages | Questions to Verify |
| :--- | :--- | :--- | :--- |
| **Hosted Commercial LLM API (e.g., OpenAI, Anthropic, Google Gemini API)** | Strong instruction following, structured JSON outputs (ideal for resume parsing and claims verification), minimal setup. | Per-token API costs; internet dependency; requires strict prompt-injection & privacy controls. | Current per-token pricing, rate limits, and whether API inputs are excluded from model training by default on the chosen tier **[VERIFY]**. |
| **Local / Self-Hosted Models (e.g., Ollama)** | Data stays local; zero per-token API fees; works offline for development. | Requires capable local hardware (RAM/GPU); smaller local models are less reliable at strict JSON claims verification; hard to host cheaply for multi-user web apps. | Hardware availability and quality benchmark on resume parsing & verification **[VERIFY]**. |
| **Provider-Agnostic Adapter + Mock Mode (Recommended Pattern)** | Keeps business logic decoupled from any single vendor; allows deterministic testing without spending API credits. | Slight extra boilerplate to define a clean `AIProvider` interface. | None—pure internal code pattern. |

---

## 5. Job Discovery Source Options

| Source | Advantages | Disadvantages | Questions to Verify |
| :--- | :--- | :--- | :--- |
| **Manual Job Entry (Required)** | Works for 100% of jobs; zero ToS risk; zero API cost. | Requires user copy/paste. | None. |
| **Company ATS Public Boards (e.g., Greenhouse / Lever public job-board JSON endpoints)** | Structured data (title, location, description, URL) directly from companies the user cares about. | Only covers companies using those specific ATS platforms; user must supply company board slug/URL or pick from an approved list. | Confirm specific endpoint terms, acceptable use, and rate-limit etiquette for each ATS **[VERIFY]**. |
| **Adzuna API** | Broad aggregated job listings across regions via an official REST API. | Requires API registration; may have query caps, regional limits, and display/attribution requirements. | Verify API key approval, free vs. commercial tier limits, caching rules (whether storing full descriptions is allowed), and attribution requirements **[VERIFY]**. |
| **Scraping Restricted Job Boards (LinkedIn, Indeed, etc.)** | *(Not an option)* | Violates ToS, brittle, legal/account-ban risk. | **Explicitly prohibited by Core Product Principles.** |

---

## 6. Transactional Email Options (Password Reset & Future Notifications)

| Option | Advantages | Disadvantages | Questions to Verify |
| :--- | :--- | :--- | :--- |
| **Dev Console / File Mailer (Local Dev Only)** | Zero setup or external accounts needed during early MVP coding. | Does not send real emails; unusable in real multi-user deployment. | Acceptable for local milestone testing only. |
| **Transactional Email API (e.g., Resend, Postmark, SendGrid, AWS SES)** | Reliable delivery for password reset tokens; clean APIs/SDKs. | Requires domain DNS verification (SPF/DKIM) for production sending; potential account approval steps. | Free-tier limits, sandbox mode restrictions (e.g., sending only to verified addresses), and pricing **[VERIFY]**. |

---

## 7. Summary of Unresolved Technical Decisions Requiring Approval

Before starting Milestone 1 (code initialization), please review and approve:

1. **Primary Tech Stack:** TypeScript (`Next.js` + `Postgres`) vs. Python (`Django` or `FastAPI` + `Postgres`) vs. BaaS (`Supabase` + frontend).
2. **Database & Hosting Target:** Local SQLite-to-Postgres path vs. PostgreSQL (Docker/hosted) from day one.
3. **AI Provider:** Which LLM API vendor/model to use for MVP, plus confirmation of its data-retention/no-training API terms **[VERIFY]**.
4. **MVP Automated Job Source:** Public company career-board endpoints (e.g., Greenhouse/Lever) and/or Adzuna API pending terms verification **[VERIFY]**.
5. **Password Reset Email Handling:** Local dev console mode initially vs. connecting a transactional email provider in MVP.
6. **File Storage for Resumes:** Local disk for MVP dev vs. cloud object storage bucket.

# JobPilot AI — Frontend (Next.js + TypeScript)

Minimal Next.js (App Router + TypeScript) frontend skeleton.

## Local Setup & Run (Windows PowerShell)

```powershell
cd frontend
npm install
Copy-Item .env.example .env.local
npm run dev
```

Open `http://localhost:3000` in your browser.

## Environment Variables

See `.env.example` for placeholder names (`NEXT_PUBLIC_API_BASE_URL`, `NEXT_PUBLIC_SUPABASE_URL`, `NEXT_PUBLIC_SUPABASE_ANON_KEY`). Never place server-only credentials in `.env.local` or `NEXT_PUBLIC_*` variables.

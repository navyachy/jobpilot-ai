# JobPilot AI - Development Roadmap

**Last updated:** 9 December 2026. `DECISIONS.md` is authoritative.

## Done

1. **Foundation:** Next.js + FastAPI skeleton.
2. **Security foundation:** Supabase Auth, ES256 verification, restricted runtime role, forced RLS, isolation tests.
3. **Resume and profile:** text-only resume upload, redaction, grounded AI profile suggestions, confirmed profile, AI consent.
4. **Preferences.**
5. **Discovery:** Adzuna search by title, duplicates flagged, run log, automatic daily search from the dashboard.
6. **Matching:** requirement checks without AI; evidence-grounded AI fit with gap plans and the claim check.
7. **Applications and packs:** status history, follow-ups, dashboard route, application packs with sentence-level claim review.

## Next

8. **Private beta deployment (free stack):** frontend on Vercel, backend on Render, production settings, invite 3-4 testers.
9. **More sources:** Jooble (key requested), then company career boards (Greenhouse, Lever, Ashby) for a target-company watchlist.
10. **Hidden-job help:** referral and outreach drafts the user sends themselves; contacts only from what the user adds.
11. **Insights:** weekly activity, response rates by source and resume version, with "not enough data yet" for small samples.
12. **Launch checklist** (see `DECISIONS.md` section 9), then public launch and pricing.

## Rules for every step

- Test with synthetic data first; tests use the mock AI and fake sources.
- Every new table: forced RLS, owner-only policy, least-privilege grants.
- Never claim improved hiring outcomes without evidence.
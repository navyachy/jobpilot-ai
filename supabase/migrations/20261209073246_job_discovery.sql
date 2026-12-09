-- ============================================================
-- JobPilot AI — Migration 0004: job discovery
--
-- Tracks where each job came from, prevents re-adding the same
-- external listing, and logs each discovery run.
-- ============================================================

SET ROLE jobpilot_owner;

-- 1. Source tracking on jobs
ALTER TABLE jobpilot.jobs
    ADD COLUMN source_kind text NOT NULL DEFAULT 'manual'
        CHECK (source_kind IN ('manual', 'adzuna', 'jooble', 'greenhouse', 'lever', 'ashby')),
    ADD COLUMN external_id text
        CHECK (char_length(external_id) BETWEEN 1 AND 200),
    ADD COLUMN posted_at timestamptz,
    ADD COLUMN discovered_at timestamptz,
    ADD COLUMN description_is_partial boolean NOT NULL DEFAULT false,
    ADD CONSTRAINT jobs_external_id_required
        CHECK (source_kind = 'manual' OR external_id IS NOT NULL);

-- One copy of each external listing per user.
CREATE UNIQUE INDEX jobs_user_source_external_uidx
    ON jobpilot.jobs (user_id, source_kind, external_id)
    WHERE external_id IS NOT NULL;

-- 2. Discovery run log
CREATE TABLE jobpilot.discovery_runs (
    id            uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id       uuid NOT NULL
                  REFERENCES jobpilot.app_users (user_id) ON DELETE CASCADE,
    started_at    timestamptz NOT NULL DEFAULT now(),
    finished_at   timestamptz,
    status        text NOT NULL DEFAULT 'running'
                  CHECK (status IN ('running', 'succeeded', 'partial', 'failed')),
    query_summary text CHECK (char_length(query_summary) <= 500),
    found_count   integer NOT NULL DEFAULT 0 CHECK (found_count >= 0),
    new_count     integer NOT NULL DEFAULT 0 CHECK (new_count >= 0),
    error         text CHECK (char_length(error) <= 500)
);

CREATE INDEX discovery_runs_user_started_idx
    ON jobpilot.discovery_runs (user_id, started_at DESC);

ALTER TABLE jobpilot.discovery_runs ENABLE ROW LEVEL SECURITY;
ALTER TABLE jobpilot.discovery_runs FORCE ROW LEVEL SECURITY;

CREATE POLICY owner_only ON jobpilot.discovery_runs FOR ALL TO jobpilot_app
    USING (user_id = (SELECT jobpilot.current_user_id()))
    WITH CHECK (user_id = (SELECT jobpilot.current_user_id()));

REVOKE ALL ON jobpilot.discovery_runs FROM PUBLIC, anon, authenticated, service_role;
GRANT SELECT, INSERT, UPDATE ON jobpilot.discovery_runs TO jobpilot_app;

-- 3. Restore the migration role.
SET ROLE postgres;

-- 4. Guard: every table in the schema must have RLS enabled and forced.
DO $guard$
BEGIN
    IF EXISTS (
        SELECT 1
        FROM pg_class c
        JOIN pg_namespace n ON n.oid = c.relnamespace
        WHERE n.nspname = 'jobpilot'
          AND c.relkind = 'r'
          AND NOT (c.relrowsecurity AND c.relforcerowsecurity)
    ) THEN
        RAISE EXCEPTION 'A jobpilot table is missing enabled+forced RLS';
    END IF;
END;
$guard$;
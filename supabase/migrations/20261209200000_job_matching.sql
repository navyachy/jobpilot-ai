-- ============================================================
-- JobPilot AI - Migration 0005: job matching
--
-- One assessment per job: hard-requirement checks (no AI) and an
-- evidence-grounded fit assessment (AI, only with consent).
-- ============================================================

SET ROLE jobpilot_owner;

CREATE TABLE jobpilot.job_assessments (
    user_id             uuid NOT NULL,
    job_id              uuid NOT NULL,
    eligibility         text NOT NULL CHECK (eligibility IN ('eligible', 'ineligible')),
    eligibility_reasons jsonb NOT NULL DEFAULT '[]'::jsonb
                        CHECK (jsonb_typeof(eligibility_reasons) = 'array'
                               AND octet_length(eligibility_reasons::text) <= 20000),
    eligibility_notes   jsonb NOT NULL DEFAULT '[]'::jsonb
                        CHECK (jsonb_typeof(eligibility_notes) = 'array'
                               AND octet_length(eligibility_notes::text) <= 20000),
    eligibility_inputs  text NOT NULL CHECK (char_length(eligibility_inputs) <= 64),
    fit                 text NOT NULL DEFAULT 'not_assessed'
                        CHECK (fit IN ('strong', 'stretch', 'weak', 'not_assessed')),
    fit_score           integer CHECK (fit_score BETWEEN 0 AND 100),
    fit_summary         text CHECK (char_length(fit_summary) <= 1000),
    matched             jsonb NOT NULL DEFAULT '[]'::jsonb
                        CHECK (jsonb_typeof(matched) = 'array'
                               AND octet_length(matched::text) <= 50000),
    gaps                jsonb NOT NULL DEFAULT '[]'::jsonb
                        CHECK (jsonb_typeof(gaps) = 'array'
                               AND octet_length(gaps::text) <= 50000),
    removed_unsupported integer NOT NULL DEFAULT 0 CHECK (removed_unsupported >= 0),
    ai_status           text NOT NULL DEFAULT 'not_requested'
                        CHECK (ai_status IN ('not_requested', 'ready', 'failed')),
    fit_inputs          text CHECK (char_length(fit_inputs) <= 64),
    assessed_at         timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, job_id),
    FOREIGN KEY (user_id, job_id) REFERENCES jobpilot.jobs (user_id, id) ON DELETE CASCADE
);

CREATE INDEX job_assessments_user_fit_idx
    ON jobpilot.job_assessments (user_id, fit, fit_score DESC);

ALTER TABLE jobpilot.job_assessments ENABLE ROW LEVEL SECURITY;
ALTER TABLE jobpilot.job_assessments FORCE ROW LEVEL SECURITY;

CREATE POLICY owner_only ON jobpilot.job_assessments FOR ALL TO jobpilot_app
    USING (user_id = (SELECT jobpilot.current_user_id()))
    WITH CHECK (user_id = (SELECT jobpilot.current_user_id()));

REVOKE ALL ON jobpilot.job_assessments FROM PUBLIC, anon, authenticated, service_role;
GRANT SELECT, INSERT, UPDATE, DELETE ON jobpilot.job_assessments TO jobpilot_app;

SET ROLE postgres;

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
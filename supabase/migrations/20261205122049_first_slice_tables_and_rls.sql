-- ============================================================
-- JobPilot AI — Migration 0002: first-slice tables and RLS
--
-- Creates user-owned tables for the first usable slice,
-- enables forced RLS keyed to the transaction-local identity
-- (decision U-09), and lets jobpilot_app log in once a
-- password is set separately (never in this file).
-- ============================================================

-- 1. Runtime role: allow login (no password yet) with short limits.
ALTER ROLE jobpilot_app WITH LOGIN;
ALTER ROLE jobpilot_app SET statement_timeout = '15s';
ALTER ROLE jobpilot_app SET idle_in_transaction_session_timeout = '30s';

-- 2. Everything below is created and owned by the schema owner.
SET ROLE jobpilot_owner;

-- 2.1 Identity helper (U-09). Returns NULL when no identity is set,
-- which makes every RLS policy below fail closed.
CREATE FUNCTION jobpilot.current_user_id()
RETURNS uuid
LANGUAGE sql
STABLE
SET search_path = ''
AS $$
    SELECT nullif(current_setting('app.user_id', true), '')::uuid
$$;

CREATE FUNCTION jobpilot.set_updated_at()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = ''
AS $$
BEGIN
    NEW.updated_at := now();
    RETURN NEW;
END;
$$;

-- 2.2 Tables
CREATE TABLE jobpilot.app_users (
    user_id       uuid PRIMARY KEY,
    account_state text NOT NULL DEFAULT 'active'
                  CHECK (account_state IN ('active', 'pending_deletion')),
    created_at    timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE jobpilot.profiles (
    user_id            uuid PRIMARY KEY
                       REFERENCES jobpilot.app_users (user_id) ON DELETE CASCADE,
    full_name          text CHECK (char_length(full_name) <= 200),
    headline           text CHECK (char_length(headline) <= 300),
    current_location   text CHECK (char_length(current_location) <= 200),
    years_experience   numeric(4,1) CHECK (years_experience BETWEEN 0 AND 70),
    notice_period_days integer CHECK (notice_period_days BETWEEN 0 AND 365),
    timezone           text NOT NULL DEFAULT 'UTC'
                       CHECK (char_length(timezone) <= 64),
    created_at         timestamptz NOT NULL DEFAULT now(),
    updated_at         timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE jobpilot.job_preferences (
    user_id                  uuid PRIMARY KEY
                             REFERENCES jobpilot.app_users (user_id) ON DELETE CASCADE,
    target_titles            text[] NOT NULL DEFAULT '{}'
                             CHECK (cardinality(target_titles) <= 50),
    industries               text[] NOT NULL DEFAULT '{}'
                             CHECK (cardinality(industries) <= 50),
    locations                text[] NOT NULL DEFAULT '{}'
                             CHECK (cardinality(locations) <= 50),
    work_modes               text[] NOT NULL DEFAULT '{}'
                             CHECK (work_modes <@ ARRAY['remote','hybrid','onsite']::text[]),
    min_salary               numeric(12,2) CHECK (min_salary >= 0),
    salary_currency          text CHECK (salary_currency ~ '^[A-Z]{3}$'),
    salary_period            text NOT NULL DEFAULT 'year'
                             CHECK (salary_period IN ('year','month','hour')),
    excluded_titles          text[] NOT NULL DEFAULT '{}'
                             CHECK (cardinality(excluded_titles) <= 100),
    excluded_companies       text[] NOT NULL DEFAULT '{}'
                             CHECK (cardinality(excluded_companies) <= 100),
    excluded_keywords        text[] NOT NULL DEFAULT '{}'
                             CHECK (cardinality(excluded_keywords) <= 100),
    max_experience_gap_years numeric(4,1)
                             CHECK (max_experience_gap_years BETWEEN 0 AND 30),
    min_match_threshold      integer NOT NULL DEFAULT 0
                             CHECK (min_match_threshold BETWEEN 0 AND 100),
    daily_review_cap         integer NOT NULL DEFAULT 20
                             CHECK (daily_review_cap BETWEEN 1 AND 500),
    created_at               timestamptz NOT NULL DEFAULT now(),
    updated_at               timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE jobpilot.jobs (
    id                  uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id             uuid NOT NULL
                        REFERENCES jobpilot.app_users (user_id) ON DELETE CASCADE,
    title               text NOT NULL CHECK (char_length(title) BETWEEN 1 AND 300),
    company             text NOT NULL CHECK (char_length(company) BETWEEN 1 AND 300),
    location            text CHECK (char_length(location) <= 200),
    work_mode           text CHECK (work_mode IN ('remote','hybrid','onsite')),
    salary_min          numeric(12,2) CHECK (salary_min >= 0),
    salary_max          numeric(12,2) CHECK (salary_max >= 0),
    salary_currency     text CHECK (salary_currency ~ '^[A-Z]{3}$'),
    salary_period       text CHECK (salary_period IN ('year','month','hour')),
    description         text NOT NULL
                        CHECK (char_length(description) BETWEEN 1 AND 100000),
    source_url          text CHECK (char_length(source_url) <= 2048
                                    AND source_url ~* '^https?://'),
    source_name         text CHECK (char_length(source_name) <= 200),
    decision            text NOT NULL DEFAULT 'undecided'
                        CHECK (decision IN ('undecided','saved','rejected')),
    rejection_reason    text CHECK (char_length(rejection_reason) <= 1000),
    duplicate_of_job_id uuid,
    created_at          timestamptz NOT NULL DEFAULT now(),
    updated_at          timestamptz NOT NULL DEFAULT now(),
    UNIQUE (user_id, id),
    CHECK (salary_min IS NULL OR salary_max IS NULL OR salary_min <= salary_max),
    CHECK (duplicate_of_job_id IS NULL OR duplicate_of_job_id <> id),
    FOREIGN KEY (user_id, duplicate_of_job_id)
        REFERENCES jobpilot.jobs (user_id, id)
        ON DELETE SET NULL (duplicate_of_job_id)
);

CREATE TABLE jobpilot.applications (
    id                uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id           uuid NOT NULL
                      REFERENCES jobpilot.app_users (user_id) ON DELETE CASCADE,
    job_id            uuid NOT NULL,
    status            text NOT NULL DEFAULT 'preparing'
                      CHECK (status IN ('preparing','applied','assessment',
                                        'interview','offer','rejected','withdrawn')),
    applied_on        date,
    notes             text CHECK (char_length(notes) <= 10000),
    next_follow_up_on date,
    created_at        timestamptz NOT NULL DEFAULT now(),
    updated_at        timestamptz NOT NULL DEFAULT now(),
    UNIQUE (user_id, id),
    FOREIGN KEY (user_id, job_id) REFERENCES jobpilot.jobs (user_id, id)
);

CREATE TABLE jobpilot.application_events (
    id             uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id        uuid NOT NULL,
    application_id uuid NOT NULL,
    event_type     text NOT NULL
                   CHECK (event_type IN ('created','status_changed','note_added')),
    from_status    text,
    to_status      text,
    actor          text NOT NULL DEFAULT 'user' CHECK (actor IN ('user','system')),
    occurred_at    timestamptz NOT NULL DEFAULT now(),
    FOREIGN KEY (user_id, application_id)
        REFERENCES jobpilot.applications (user_id, id) ON DELETE CASCADE
);

-- 2.3 Indexes
CREATE INDEX jobs_user_created_idx ON jobpilot.jobs (user_id, created_at DESC);
CREATE INDEX jobs_user_duplicate_idx ON jobpilot.jobs (user_id, duplicate_of_job_id)
    WHERE duplicate_of_job_id IS NOT NULL;
CREATE INDEX applications_user_status_idx ON jobpilot.applications (user_id, status);
CREATE INDEX applications_user_job_idx ON jobpilot.applications (user_id, job_id);
CREATE INDEX application_events_app_idx
    ON jobpilot.application_events (user_id, application_id, occurred_at);

-- 2.4 updated_at triggers
CREATE TRIGGER set_updated_at BEFORE UPDATE ON jobpilot.profiles
    FOR EACH ROW EXECUTE FUNCTION jobpilot.set_updated_at();
CREATE TRIGGER set_updated_at BEFORE UPDATE ON jobpilot.job_preferences
    FOR EACH ROW EXECUTE FUNCTION jobpilot.set_updated_at();
CREATE TRIGGER set_updated_at BEFORE UPDATE ON jobpilot.jobs
    FOR EACH ROW EXECUTE FUNCTION jobpilot.set_updated_at();
CREATE TRIGGER set_updated_at BEFORE UPDATE ON jobpilot.applications
    FOR EACH ROW EXECUTE FUNCTION jobpilot.set_updated_at();

-- 2.5 Row Level Security: enabled, forced, owner-only
ALTER TABLE jobpilot.app_users          ENABLE ROW LEVEL SECURITY;
ALTER TABLE jobpilot.app_users          FORCE ROW LEVEL SECURITY;
ALTER TABLE jobpilot.profiles           ENABLE ROW LEVEL SECURITY;
ALTER TABLE jobpilot.profiles           FORCE ROW LEVEL SECURITY;
ALTER TABLE jobpilot.job_preferences    ENABLE ROW LEVEL SECURITY;
ALTER TABLE jobpilot.job_preferences    FORCE ROW LEVEL SECURITY;
ALTER TABLE jobpilot.jobs               ENABLE ROW LEVEL SECURITY;
ALTER TABLE jobpilot.jobs               FORCE ROW LEVEL SECURITY;
ALTER TABLE jobpilot.applications       ENABLE ROW LEVEL SECURITY;
ALTER TABLE jobpilot.applications       FORCE ROW LEVEL SECURITY;
ALTER TABLE jobpilot.application_events ENABLE ROW LEVEL SECURITY;
ALTER TABLE jobpilot.application_events FORCE ROW LEVEL SECURITY;

CREATE POLICY owner_only ON jobpilot.app_users FOR ALL TO jobpilot_app
    USING (user_id = (SELECT jobpilot.current_user_id()))
    WITH CHECK (user_id = (SELECT jobpilot.current_user_id()));
CREATE POLICY owner_only ON jobpilot.profiles FOR ALL TO jobpilot_app
    USING (user_id = (SELECT jobpilot.current_user_id()))
    WITH CHECK (user_id = (SELECT jobpilot.current_user_id()));
CREATE POLICY owner_only ON jobpilot.job_preferences FOR ALL TO jobpilot_app
    USING (user_id = (SELECT jobpilot.current_user_id()))
    WITH CHECK (user_id = (SELECT jobpilot.current_user_id()));
CREATE POLICY owner_only ON jobpilot.jobs FOR ALL TO jobpilot_app
    USING (user_id = (SELECT jobpilot.current_user_id()))
    WITH CHECK (user_id = (SELECT jobpilot.current_user_id()));
CREATE POLICY owner_only ON jobpilot.applications FOR ALL TO jobpilot_app
    USING (user_id = (SELECT jobpilot.current_user_id()))
    WITH CHECK (user_id = (SELECT jobpilot.current_user_id()));
CREATE POLICY owner_only ON jobpilot.application_events FOR ALL TO jobpilot_app
    USING (user_id = (SELECT jobpilot.current_user_id()))
    WITH CHECK (user_id = (SELECT jobpilot.current_user_id()));

-- 2.6 Privileges: least privilege for the runtime role
REVOKE ALL ON ALL TABLES IN SCHEMA jobpilot
    FROM PUBLIC, anon, authenticated, service_role;

GRANT EXECUTE ON FUNCTION jobpilot.current_user_id() TO jobpilot_app;

-- app_users: the app may create its own row but never set account_state.
GRANT SELECT, INSERT (user_id) ON jobpilot.app_users TO jobpilot_app;
GRANT SELECT, INSERT, UPDATE ON jobpilot.profiles, jobpilot.job_preferences
    TO jobpilot_app;
GRANT SELECT, INSERT, UPDATE, DELETE ON jobpilot.jobs, jobpilot.applications
    TO jobpilot_app;
-- History is append-only for the app.
GRANT SELECT, INSERT ON jobpilot.application_events TO jobpilot_app;

-- 3. Restore the migration role (same pattern as migration 0001).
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
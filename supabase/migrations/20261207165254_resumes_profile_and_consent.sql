-- ============================================================
-- JobPilot AI — Migration 0003: resumes, confirmed profile, AI consent
--
-- Resumes are stored as extracted text only (no files).
-- AI suggestions stay separate from the user-confirmed profile.
-- ============================================================

SET ROLE jobpilot_owner;

-- 1. Profile additions
ALTER TABLE jobpilot.profiles
    ADD COLUMN verified_profile jsonb NOT NULL DEFAULT '{}'::jsonb
        CHECK (jsonb_typeof(verified_profile) = 'object'
               AND octet_length(verified_profile::text) <= 200000),
    ADD COLUMN profile_confirmed_at timestamptz,
    ADD COLUMN ai_consent boolean NOT NULL DEFAULT false,
    ADD COLUMN ai_consent_at timestamptz;

-- 2. Resume versions (text only)
CREATE TABLE jobpilot.resumes (
    id                uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    user_id           uuid NOT NULL
                      REFERENCES jobpilot.app_users (user_id) ON DELETE CASCADE,
    label             text NOT NULL CHECK (char_length(label) BETWEEN 1 AND 120),
    original_filename text CHECK (char_length(original_filename) <= 255),
    file_type         text NOT NULL CHECK (file_type IN ('pdf', 'docx', 'txt')),
    content_text      text NOT NULL CHECK (char_length(content_text) BETWEEN 1 AND 60000),
    is_primary        boolean NOT NULL DEFAULT false,
    suggestion_status text NOT NULL DEFAULT 'not_requested'
                      CHECK (suggestion_status IN ('not_requested', 'pending', 'ready', 'failed')),
    suggested_profile jsonb
                      CHECK (suggested_profile IS NULL
                             OR (jsonb_typeof(suggested_profile) = 'object'
                                 AND octet_length(suggested_profile::text) <= 200000)),
    created_at        timestamptz NOT NULL DEFAULT now(),
    updated_at        timestamptz NOT NULL DEFAULT now(),
    UNIQUE (user_id, id)
);

CREATE UNIQUE INDEX resumes_one_primary_per_user
    ON jobpilot.resumes (user_id) WHERE is_primary;
CREATE INDEX resumes_user_created_idx
    ON jobpilot.resumes (user_id, created_at DESC);

CREATE TRIGGER set_updated_at BEFORE UPDATE ON jobpilot.resumes
    FOR EACH ROW EXECUTE FUNCTION jobpilot.set_updated_at();

-- 3. At most three resume versions per user, enforced in the database.
CREATE FUNCTION jobpilot.enforce_resume_limit()
RETURNS trigger
LANGUAGE plpgsql
SET search_path = ''
AS $$
BEGIN
    IF (SELECT count(*) FROM jobpilot.resumes WHERE user_id = NEW.user_id) >= 3 THEN
        RAISE EXCEPTION 'resume limit reached' USING ERRCODE = 'check_violation';
    END IF;
    RETURN NEW;
END;
$$;

CREATE TRIGGER enforce_resume_limit BEFORE INSERT ON jobpilot.resumes
    FOR EACH ROW EXECUTE FUNCTION jobpilot.enforce_resume_limit();

-- 4. Row Level Security: enabled, forced, owner-only
ALTER TABLE jobpilot.resumes ENABLE ROW LEVEL SECURITY;
ALTER TABLE jobpilot.resumes FORCE ROW LEVEL SECURITY;

CREATE POLICY owner_only ON jobpilot.resumes FOR ALL TO jobpilot_app
    USING (user_id = (SELECT jobpilot.current_user_id()))
    WITH CHECK (user_id = (SELECT jobpilot.current_user_id()));

-- 5. Privileges
REVOKE ALL ON jobpilot.resumes FROM PUBLIC, anon, authenticated, service_role;
GRANT SELECT, INSERT, UPDATE, DELETE ON jobpilot.resumes TO jobpilot_app;

-- 6. Restore the migration role.
SET ROLE postgres;

-- 7. Guard: every table in the schema must have RLS enabled and forced.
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
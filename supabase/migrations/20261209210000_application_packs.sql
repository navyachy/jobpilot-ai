-- ============================================================
-- JobPilot AI - Migration 0006: application packs
--
-- AI drafts (summary, cover letter, answers) per application,
-- with the claim review that was run on them.
-- ============================================================

SET ROLE jobpilot_owner;

CREATE TABLE jobpilot.application_packs (
    user_id        uuid NOT NULL,
    application_id uuid NOT NULL,
    summary        text NOT NULL DEFAULT '' CHECK (char_length(summary) <= 2000),
    cover_letter   text NOT NULL DEFAULT '' CHECK (char_length(cover_letter) <= 6000),
    answers        jsonb NOT NULL DEFAULT '[]'::jsonb
                   CHECK (jsonb_typeof(answers) = 'array' AND octet_length(answers::text) <= 20000),
    flags          jsonb NOT NULL DEFAULT '[]'::jsonb
                   CHECK (jsonb_typeof(flags) = 'array' AND octet_length(flags::text) <= 20000),
    placeholders   jsonb NOT NULL DEFAULT '[]'::jsonb
                   CHECK (jsonb_typeof(placeholders) = 'array' AND octet_length(placeholders::text) <= 5000),
    edited_by_user boolean NOT NULL DEFAULT false,
    generated_at   timestamptz NOT NULL DEFAULT now(),
    updated_at     timestamptz NOT NULL DEFAULT now(),
    PRIMARY KEY (user_id, application_id),
    FOREIGN KEY (user_id, application_id)
        REFERENCES jobpilot.applications (user_id, id) ON DELETE CASCADE
);

CREATE TRIGGER set_updated_at BEFORE UPDATE ON jobpilot.application_packs
    FOR EACH ROW EXECUTE FUNCTION jobpilot.set_updated_at();

ALTER TABLE jobpilot.application_packs ENABLE ROW LEVEL SECURITY;
ALTER TABLE jobpilot.application_packs FORCE ROW LEVEL SECURITY;

CREATE POLICY owner_only ON jobpilot.application_packs FOR ALL TO jobpilot_app
    USING (user_id = (SELECT jobpilot.current_user_id()))
    WITH CHECK (user_id = (SELECT jobpilot.current_user_id()));

REVOKE ALL ON jobpilot.application_packs FROM PUBLIC, anon, authenticated, service_role;
GRANT SELECT, INSERT, UPDATE, DELETE ON jobpilot.application_packs TO jobpilot_app;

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
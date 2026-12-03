
-- ============================================================
-- JobPilot AI
-- Migration 0001: Security roles and private schema
--
-- Target: Supabase hosted PostgreSQL 17
-- Status: REVIEW DRAFT - NOT APPROVED FOR EXECUTION
--
-- Creates:
--   jobpilot_owner
--   jobpilot_app
--   jobpilot schema
--
-- Does NOT:
--   Create application tables
--   Grant table-level CRUD privileges
--   Create RLS policies
--   Configure database passwords
--   Enable runtime login
--   Modify Supabase-managed roles or schemas
--
-- IMPORTANT ADMINISTRATIVE BOUNDARY:
-- postgres retains ADMIN membership in roles it creates.
-- jobpilot_owner is NOT isolated from the trusted
-- Supabase database administrator.
--
-- MIGRATION IDENTITY:
-- The CLI may connect through a temporary login role.
-- session_user remains that login role throughout this
-- migration. SET ROLE changes current_user, the effective
-- role, not session_user.
-- ============================================================


-- ============================================================
-- 1. STRICT HOSTED-ENVIRONMENT PREFLIGHT
-- ============================================================

DO $preflight$
DECLARE
    v_superuser BOOLEAN;
    v_createrole BOOLEAN;
    v_inherit BOOLEAN;
    v_canlogin BOOLEAN;
    v_bypassrls BOOLEAN;
BEGIN
    IF current_user <> 'postgres' THEN
        RAISE EXCEPTION
            'Unexpected migration identity: expected postgres, got %',
            current_user;
    END IF;

    SELECT
        rolsuper,
        rolcreaterole,
        rolinherit,
        rolcanlogin,
        rolbypassrls
    INTO
        v_superuser,
        v_createrole,
        v_inherit,
        v_canlogin,
        v_bypassrls
    FROM pg_roles
    WHERE rolname = 'postgres';

    IF NOT FOUND THEN
        RAISE EXCEPTION 'Required postgres role not found';
    END IF;

    IF v_superuser IS DISTINCT FROM FALSE
       OR v_createrole IS DISTINCT FROM TRUE
       OR v_inherit IS DISTINCT FROM TRUE
       OR v_canlogin IS DISTINCT FROM TRUE
       OR v_bypassrls IS DISTINCT FROM TRUE
    THEN
        RAISE EXCEPTION
            'Hosted postgres role attributes differ from reviewed baseline';
    END IF;

    IF current_database() <> 'postgres' THEN
        RAISE EXCEPTION
            'Unexpected database: %',
            current_database();
    END IF;

    IF current_setting('server_version_num')::INTEGER
       NOT BETWEEN 170000 AND 179999
    THEN
        RAISE EXCEPTION
            'This migration requires PostgreSQL 17';
    END IF;

    IF NOT has_database_privilege(
        current_user,
        current_database(),
        'CREATE'
    ) THEN
        RAISE EXCEPTION
            'Migration identity lacks database CREATE privilege';
    END IF;

    IF (
        SELECT COUNT(*)
        FROM pg_roles
        WHERE rolname IN ('anon', 'authenticated', 'service_role')
    ) <> 3 THEN
        RAISE EXCEPTION
            'Required Supabase API roles are missing';
    END IF;

    IF EXISTS (
        SELECT 1
        FROM pg_roles
        WHERE rolname IN ('jobpilot_owner', 'jobpilot_app')
    ) THEN
        RAISE EXCEPTION
            'JobPilot role already exists; manual review required';
    END IF;

    IF EXISTS (
        SELECT 1
        FROM pg_namespace
        WHERE nspname = 'jobpilot'
    ) THEN
        RAISE EXCEPTION
            'jobpilot schema already exists; manual review required';
    END IF;
END;
$preflight$;


-- ============================================================
-- 2. CREATE RESTRICTED ROLES
-- ============================================================

CREATE ROLE jobpilot_owner
WITH
    NOLOGIN
    NOINHERIT
    NOSUPERUSER
    NOCREATEDB
    NOCREATEROLE
    NOREPLICATION
    NOBYPASSRLS;

-- PostgreSQL automatically grants the role creator an ADMIN
-- membership through the bootstrap superuser. Its expected
-- options are ADMIN=true, INHERIT=false, SET=false.
--
-- This additional grant gives postgres a separate SET
-- membership. It does not grant ADMIN through this record.

GRANT jobpilot_owner TO postgres
WITH ADMIN FALSE, INHERIT FALSE, SET TRUE;


CREATE ROLE jobpilot_app
WITH
    NOLOGIN
    NOINHERIT
    NOSUPERUSER
    NOCREATEDB
    NOCREATEROLE
    NOREPLICATION
    NOBYPASSRLS;


-- ============================================================
-- 3. VERIFY THE MIGRATION SESSION CAN ASSUME OWNER ROLE
-- ============================================================

-- session_user remains the original CLI login identity.
-- This checks that the actual login session can SET ROLE
-- to jobpilot_owner through its available memberships.

DO $session_membership_check$
BEGIN
    IF NOT pg_has_role(
        session_user,
        'jobpilot_owner',
        'SET'
    ) THEN
        RAISE EXCEPTION
            'Migration session cannot SET ROLE jobpilot_owner';
    END IF;
END;
$session_membership_check$;


-- ============================================================
-- 4. CREATE PRIVATE SCHEMA WITH CORRECT PRIVILEGE ORDER
-- ============================================================

-- IMPORTANT:
-- postgres is still the effective role here and supplies
-- the database-level CREATE privilege.
--
-- The schema is explicitly owned by jobpilot_owner.
-- Do NOT grant CREATE ON DATABASE to jobpilot_owner
-- merely to make schema creation possible.

CREATE SCHEMA jobpilot AUTHORIZATION jobpilot_owner;


-- Only after schema creation do we switch to the owner role.
SET ROLE jobpilot_owner;


-- ============================================================
-- 5. PRIVATE SCHEMA ACCESS RESTRICTIONS
-- ============================================================

REVOKE ALL ON SCHEMA jobpilot
FROM PUBLIC, anon, authenticated, service_role;

GRANT USAGE ON SCHEMA jobpilot TO jobpilot_app;


-- ============================================================
-- 6. GLOBAL DEFAULT FUNCTION PRIVILEGE RESTRICTION
-- ============================================================

-- This is a GLOBAL default-privilege change for future
-- functions and procedures created by jobpilot_owner
-- across ALL schemas in the CURRENT DATABASE.
--
-- It does not affect:
--   - Existing functions or procedures
--   - Objects created by other roles
--   - Other databases
--
-- It prevents PUBLIC from receiving the default EXECUTE
-- privilege on future functions/procedures created by
-- jobpilot_owner.

ALTER DEFAULT PRIVILEGES
REVOKE EXECUTE ON FUNCTIONS FROM PUBLIC;


-- ============================================================
-- 7. RESTORE THE EFFECTIVE ROLE TO POSTGRES
-- ============================================================

-- session_user remains the original CLI login role.
-- SET ROLE changes current_user, the effective role.
--
-- Explicitly restore the effective role to postgres.
-- Do NOT use RESET ROLE: on the temporary CLI login path,
-- RESET ROLE may restore the temporary login role instead.

SET ROLE postgres;


-- ============================================================
-- 8. POST-MIGRATION SECURITY ASSERTIONS
-- ============================================================

DO $verification$
DECLARE
    v_owner_membership_rows INTEGER;
    v_owner_admin_rows INTEGER;
    v_owner_set_rows INTEGER;
    v_app_membership_rows INTEGER;
    v_app_admin_rows INTEGER;
BEGIN

    -- --------------------------------------------------------
    -- 8.1 Effective migration role
    -- --------------------------------------------------------

    IF current_user <> 'postgres' THEN
        RAISE EXCEPTION
            'Effective migration role was not restored to postgres';
    END IF;


    -- --------------------------------------------------------
    -- 8.2 Owner role attributes
    -- --------------------------------------------------------

    IF NOT EXISTS (
        SELECT 1
        FROM pg_roles
        WHERE rolname = 'jobpilot_owner'
          AND NOT rolcanlogin
          AND NOT rolsuper
          AND NOT rolcreatedb
          AND NOT rolcreaterole
          AND NOT rolreplication
          AND NOT rolbypassrls
          AND NOT rolinherit
    ) THEN
        RAISE EXCEPTION
            'jobpilot_owner role attributes are incorrect';
    END IF;


    -- --------------------------------------------------------
    -- 8.3 Runtime role attributes
    -- --------------------------------------------------------

    IF NOT EXISTS (
        SELECT 1
        FROM pg_roles
        WHERE rolname = 'jobpilot_app'
          AND NOT rolcanlogin
          AND NOT rolsuper
          AND NOT rolcreatedb
          AND NOT rolcreaterole
          AND NOT rolreplication
          AND NOT rolbypassrls
          AND NOT rolinherit
    ) THEN
        RAISE EXCEPTION
            'jobpilot_app role attributes are incorrect';
    END IF;


    -- --------------------------------------------------------
    -- 8.4 Owner membership records
    -- --------------------------------------------------------

    SELECT COUNT(*)
    INTO v_owner_membership_rows
    FROM pg_auth_members m
    WHERE m.roleid = 'jobpilot_owner'::regrole
      AND m.member = 'postgres'::regrole;

    IF v_owner_membership_rows <> 2 THEN
        RAISE EXCEPTION
            'Unexpected jobpilot_owner membership record count: %',
            v_owner_membership_rows;
    END IF;


    -- Automatic ADMIN membership, granted by a superuser.
    SELECT COUNT(*)
    INTO v_owner_admin_rows
    FROM pg_auth_members m
    JOIN pg_roles g ON g.oid = m.grantor
    WHERE m.roleid = 'jobpilot_owner'::regrole
      AND m.member = 'postgres'::regrole
      AND g.rolsuper
      AND m.admin_option
      AND NOT m.inherit_option
      AND NOT m.set_option;

    IF v_owner_admin_rows <> 1 THEN
        RAISE EXCEPTION
            'Expected exactly one automatic ADMIN membership';
    END IF;


    -- Separate SET membership granted by postgres.
    SELECT COUNT(*)
    INTO v_owner_set_rows
    FROM pg_auth_members m
    JOIN pg_roles g ON g.oid = m.grantor
    WHERE m.roleid = 'jobpilot_owner'::regrole
      AND m.member = 'postgres'::regrole
      AND g.rolname = 'postgres'
      AND NOT m.admin_option
      AND NOT m.inherit_option
      AND m.set_option;

    IF v_owner_set_rows <> 1 THEN
        RAISE EXCEPTION
            'Expected exactly one additional controlled SET membership';
    END IF;


    -- --------------------------------------------------------
    -- 8.5 Runtime role membership records
    -- --------------------------------------------------------

    SELECT COUNT(*)
    INTO v_app_membership_rows
    FROM pg_auth_members m
    WHERE m.roleid = 'jobpilot_app'::regrole
      AND m.member = 'postgres'::regrole;

    IF v_app_membership_rows <> 1 THEN
        RAISE EXCEPTION
            'Unexpected jobpilot_app membership record count';
    END IF;


    SELECT COUNT(*)
    INTO v_app_admin_rows
    FROM pg_auth_members m
    JOIN pg_roles g ON g.oid = m.grantor
    WHERE m.roleid = 'jobpilot_app'::regrole
      AND m.member = 'postgres'::regrole
      AND g.rolsuper
      AND m.admin_option
      AND NOT m.inherit_option
      AND NOT m.set_option;

    IF v_app_admin_rows <> 1 THEN
        RAISE EXCEPTION
            'Expected automatic ADMIN membership for postgres on app role';
    END IF;


    -- --------------------------------------------------------
    -- 8.6 Application roles must remain separated
    -- --------------------------------------------------------

    IF pg_has_role(
        'jobpilot_app',
        'jobpilot_owner',
        'MEMBER'
    ) THEN
        RAISE EXCEPTION
            'jobpilot_app must not belong to jobpilot_owner';
    END IF;


    -- --------------------------------------------------------
    -- 8.7 Supabase API roles must not belong to JobPilot roles
    -- --------------------------------------------------------

    IF pg_has_role('anon', 'jobpilot_owner', 'MEMBER')
       OR pg_has_role('anon', 'jobpilot_app', 'MEMBER')
    THEN
        RAISE EXCEPTION
            'anon must not belong to either JobPilot role';
    END IF;

    IF pg_has_role('authenticated', 'jobpilot_owner', 'MEMBER')
       OR pg_has_role('authenticated', 'jobpilot_app', 'MEMBER')
    THEN
        RAISE EXCEPTION
            'authenticated must not belong to either JobPilot role';
    END IF;

    IF pg_has_role('service_role', 'jobpilot_owner', 'MEMBER')
       OR pg_has_role('service_role', 'jobpilot_app', 'MEMBER')
    THEN
        RAISE EXCEPTION
            'service_role must not belong to either JobPilot role';
    END IF;


    -- --------------------------------------------------------
    -- 8.8 Schema ownership
    -- --------------------------------------------------------

    IF NOT EXISTS (
        SELECT 1
        FROM pg_namespace
        WHERE nspname = 'jobpilot'
          AND nspowner = 'jobpilot_owner'::regrole
    ) THEN
        RAISE EXCEPTION
            'Private schema ownership is incorrect';
    END IF;


    -- --------------------------------------------------------
    -- 8.9 PUBLIC must not have direct schema privileges
    -- --------------------------------------------------------

    IF EXISTS (
        SELECT 1
        FROM pg_namespace n
        CROSS JOIN LATERAL aclexplode(
            COALESCE(
                n.nspacl,
                acldefault('n', n.nspowner)
            )
        ) a
        WHERE n.nspname = 'jobpilot'
          AND a.grantee = 0
          AND a.privilege_type IN ('USAGE', 'CREATE')
    ) THEN
        RAISE EXCEPTION
            'PUBLIC has unintended jobpilot schema privileges';
    END IF;


    -- --------------------------------------------------------
    -- 8.10 Effective API-role schema access
    -- --------------------------------------------------------

    IF has_schema_privilege('anon', 'jobpilot', 'USAGE')
       OR has_schema_privilege('anon', 'jobpilot', 'CREATE')
    THEN
        RAISE EXCEPTION
            'anon has unintended jobpilot schema access';
    END IF;

    IF has_schema_privilege('authenticated', 'jobpilot', 'USAGE')
       OR has_schema_privilege('authenticated', 'jobpilot', 'CREATE')
    THEN
        RAISE EXCEPTION
            'authenticated has unintended jobpilot schema access';
    END IF;

    IF has_schema_privilege('service_role', 'jobpilot', 'USAGE')
       OR has_schema_privilege('service_role', 'jobpilot', 'CREATE')
    THEN
        RAISE EXCEPTION
            'service_role has unintended jobpilot schema access';
    END IF;


    -- --------------------------------------------------------
    -- 8.11 Runtime role gets USAGE but not CREATE
    -- --------------------------------------------------------

    IF NOT has_schema_privilege(
        'jobpilot_app',
        'jobpilot',
        'USAGE'
    ) THEN
        RAISE EXCEPTION
            'jobpilot_app is missing schema USAGE';
    END IF;

    IF has_schema_privilege(
        'jobpilot_app',
        'jobpilot',
        'CREATE'
    ) THEN
        RAISE EXCEPTION
            'jobpilot_app unexpectedly has schema CREATE';
    END IF;


    -- --------------------------------------------------------
    -- 8.12 Global default function ACL verification
    -- --------------------------------------------------------

    IF NOT EXISTS (
        SELECT 1
        FROM pg_default_acl d
        WHERE d.defaclrole = 'jobpilot_owner'::regrole
          AND d.defaclnamespace = 0
          AND d.defaclobjtype = 'f'
          AND NOT EXISTS (
              SELECT 1
              FROM aclexplode(d.defaclacl) a
              WHERE a.grantee = 0
                AND a.privilege_type = 'EXECUTE'
          )
    ) THEN
        RAISE EXCEPTION
            'Global default PUBLIC EXECUTE restriction is missing';
    END IF;

END;
$verification$;


-- ============================================================
-- END OF MIGRATION 0001
-- ============================================================

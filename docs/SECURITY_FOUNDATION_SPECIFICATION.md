# JobPilot AI — Security Foundation Specification

**Version:** 1.3
**Date:** 4 December 2026
**Status:** Proposed — awaiting owner approval. Exceptions: the identity-context architecture in Section 6 is approved at the architectural level only (`DECISIONS.md`, DA-15), and the role separation in Section 3.2 follows the approved direction in `DECISIONS.md`, DA-16. Implementation of either is not approved beyond what Migration 0001 already applied.
**Authority:** `DECISIONS.md` and `ARCHITECTURE.md`
**Change note (v1.3):** Focused corrections.
- Section 3.2 is aligned with DA-16 and separates what Migration 0001 completed from remaining work.
- Section 3.3 is aligned with DA-16's ownership limits for a possible `jobpilot_identity`, which remains unapproved.
- Section 4 now distinguishes ordinary application objects from separately approved security infrastructure objects.
- Section 6.3 defines the intended `EXECUTE` boundary for the identity verifier: `jobpilot_app` is included where RLS requires it; PUBLIC and unneeded API roles are excluded.
- New Section 6.7 compares designs for restricting the verifier to the intended HMAC key in Vault. No design has been demonstrated or approved.
- New Section 6.8 adds Stage 3 requirements for timestamp precision, maximum lifetime, clock skew, length limits and accepted key identifiers.
- New Sections 11.1–11.3 strengthen account-deletion enforcement so that blocked status stops every protected transaction, and set out the options and open details.
- Related isolation tests and acceptance criteria 6, 9, 14 and 15 are extended.

No existing requirement was removed or weakened.

**Previous change note (v1.2):** Replaced the unauthenticated `set_config('app.user_id', ...)` identity proposal with the approved HMAC-SHA256-authenticated transaction-local identity architecture (U-09). Added the proposed `jobpilot_identity` role, HMAC key requirements, trust boundaries and verified platform capabilities. HMAC is described as a message authentication code; `SECURITY DEFINER` is unapproved; constant-time comparison is not assumed; Vault suitability is unproven; identity context is required in every transaction; `jobpilot_app` LOGIN is a future state.

## 1. Purpose

Establish the security foundation required for JobPilot AI's multi-user architecture.

The system must enforce user isolation at the backend and database layers, protect uploaded documents, verify authentication independently, and provide auditable security controls.

No security requirement in this document should be considered implemented until verified by tests.

## 2. Approved architecture

- Frontend: Next.js + TypeScript.
- Backend: Python + FastAPI.
- Database: Supabase PostgreSQL.
- Authentication: Supabase Auth.
- Database access: SQLAlchemy + psycopg.
- Migration system: Supabase CLI SQL migrations.
- Application architecture: Modular monolith.
- Private application schema: `jobpilot`.
- Browser-to-backend communication: Bearer access token.
- Database identity context: HMAC-SHA256-authenticated transaction-local identity (architecture approved, DA-15; not implemented).
- Initial AI provider: Mock mode.

The browser must not directly access private application tables through the Supabase Data API.

## 3. Database role architecture

### 3.1 Approved requirements

The migration workflow must use privileged database access separately from normal application access.

The FastAPI runtime must use a dedicated PostgreSQL login role:

`jobpilot_app`

The intended production runtime role will have LOGIN only after the credential-provisioning process is reviewed and approved. The existing role remains NOLOGIN (`DECISIONS.md`, DA-02 clarification).

Requirements:

- No SUPERUSER.
- No BYPASSRLS.
- Not the owner of application tables.
- No inherited role membership that grants ownership, superuser or RLS bypass.
- Only necessary schema, table, sequence and function permissions.
- No arbitrary schema modification privileges.
- No access to Vault secrets or to the HMAC identity key, directly, through role membership, or indirectly (for example through functions it can execute). Direct grants are currently absent; indirect access must be tested during Stage 3.

The runtime must never use `postgres` or `service_role` for ordinary user-data queries.

### 3.2 Ownership strategy (DA-16)

Database ownership follows `DECISIONS.md` DA-16, an approved architectural direction (4 December 2026). DA-16 is authoritative; this summary does not change it:

- `jobpilot_owner` is a restricted NOLOGIN role that owns the private `jobpilot` schema and application database objects. Narrowly scoped security infrastructure objects whose ownership is separately approved under the security architecture are excluded.
- `jobpilot_app` is the runtime role. It must not own application objects, bypass RLS, or inherit, assume or be a member of `jobpilot_owner`.
- The privileged Supabase migration executor remains separate from both JobPilot roles.
- `postgres` remains a trusted Supabase administrative role; this design does not claim isolation from it.
- Runtime login provisioning and credentials require a separate security review and are not approved.

**Completed by Migration 0001** (applied and verified on the hosted project; see `SECURITY_FOUNDATION_MIGRATION_PLAN.md`, Sections 3, 4 and 15.1):

- `jobpilot_owner` and `jobpilot_app` exist with NOLOGIN, NOINHERIT, NOSUPERUSER, NOCREATEDB, NOCREATEROLE, NOREPLICATION and NOBYPASSRLS.
- `jobpilot_app` is not a member of `jobpilot_owner`. `anon`, `authenticated` and `service_role` are not members of either role.
- The `jobpilot` schema exists and is owned by `jobpilot_owner`. PUBLIC and the API roles have no USAGE on it. `jobpilot_app` has USAGE but not CREATE.
- Default privileges for functions and procedures created by `jobpilot_owner` grant no `EXECUTE` to PUBLIC.
- The migration was executed by the privileged migration executor, separately from both JobPilot roles. `postgres` retains ADMIN membership in both roles.

**Remaining work:**

- Default privileges for future tables and sequences, to be defined with the first table migration.
- The mechanism by which each future migration gives application objects `jobpilot_owner` ownership, reviewed with that migration.
- Behavioural proof that `jobpilot_app` cannot bypass RLS or read other users' rows (Stage 4), and that it cannot access unnecessary platform-managed objects (Stage 9).
- Ownership and placement of any security infrastructure objects, including the proposed `jobpilot_identity` (Section 3.3), to be separately approved in Stage 3.
- Runtime login provisioning and credentials (separate security review; not approved).

Any further change to ownership, role membership or default privileges requires a reviewed design before any migration implementing it is executed.

### 3.3 Identity-verification role (proposed — not approved)

The identity architecture in Section 6 proposes a dedicated role for the database side of identity verification. **This role does not exist and is not approved.** Whether to adopt it is a Stage 3 design item that requires separate design and implementation approval. DA-16 limits what such a role could own if it is adopted; DA-16 does not approve the role.

| Role | Responsibility | Status |
|---|---|---|
| `jobpilot_owner` | Owns the private application schema and ordinary application objects. Separately approved security infrastructure objects are excluded (DA-16). | Exists (Migration 0001) as NOLOGIN. |
| `jobpilot_app` | FastAPI runtime role. Has NOBYPASSRLS; behavioural RLS proof is pending (Stage 4). Intended to have no direct or indirect access to Vault secrets or the HMAC key. Direct grants are currently absent; indirect access must be tested during Stage 3. Needs `EXECUTE` on the identity verifier if RLS policies call it (Section 6.3). | Exists (Migration 0001) as NOLOGIN. No login configured. |
| `jobpilot_identity` | Proposed dedicated NOLOGIN role. If adopted, it may own only the specifically approved identity-verification function and any strictly necessary supporting objects (DA-16). Whether that function uses `SECURITY DEFINER` is not approved (Section 6.3). | Proposed only. Not created. Not approved. |
| `postgres` | Trusted migration and administrative role. | Exists (platform). |

If adopted, `jobpilot_identity`:

- must meet the same attribute restrictions as the other JobPilot roles (NOLOGIN, NOSUPERUSER, NOBYPASSRLS, no CREATEDB/CREATEROLE/REPLICATION);
- may own only the specifically approved identity-verification function and any strictly necessary supporting objects. It must not own application tables or other ordinary application objects;
- must have its privileges and ownership boundaries independently reviewed, including any Vault or `pgcrypto` access (Section 6.7);
- must not have `jobpilot_app` as a member, because membership could let the runtime act as the role that can read the key.

## 4. Private application schema

Create the private schema:

`jobpilot`

Ordinary application tables, functions, sequences and other application objects reside in `jobpilot` and are owned by `jobpilot_owner` (DA-16).

Separately approved security infrastructure objects, such as a Stage 3 identity-verification function or key-access object, may have a different owner. They may be placed in `jobpilot` or in a separate private schema. Their ownership and placement must be approved in Stage 3. Any schema that holds them must stay outside the Data API exposed schemas and must meet requirements 1, 3 and 5 below.

Placement affects privileges. A role that creates or receives ownership of a function needs CREATE on the function's schema at that time. Placing a separately owned function in `jobpilot` may therefore require CREATE on `jobpilot` for its owner. Stage 3 must address this.

Requirements:

1. Keep the schema outside Supabase Data API exposed schemas.
2. Do not grant application-table access to `anon` or `authenticated`.
3. Remove unnecessary PUBLIC privileges on application-owned objects.
4. Grant only required permissions to `jobpilot_app`.
5. Configure intentional default privileges.
6. Keep application data out of `public`.

Existing exposed schemas are:

- `public`
- `graphql_public`

The existing Data API configuration should remain unchanged initially.

## 5. JWT verification

FastAPI must verify the Supabase access token before trusting its user identity.

Required validation:

- Signature.
- Configured algorithm allowlist.
- Issuer.
- Audience.
- Expiry and applicable time claims.
- Subject UUID.
- Expected authenticated-user role claim.

The actual signing-key configuration must be inspected before selecting a verification implementation.

JWKS is preferred for asymmetric signing keys. The project must not assume ES256, RS256 or legacy HS256 without inspection.

Do not rotate signing keys during inspection.

The JWT role claim is distinct from the PostgreSQL login role `jobpilot_app`.

The HMAC identity payload in Section 6 is a separate, internal value. It is not a JWT, it is created only after the JWT has been verified, and it is never issued to the browser.

## 6. Protected request lifecycle

Every protected user-data request must follow this order:

1. Receive the bearer token.
2. Verify the JWT (Section 5).
3. Extract and validate the user UUID.
4. Build the canonical identity payload and compute its HMAC-SHA256 tag (Sections 6.1 and 6.2). This happens before the database transaction opens.
5. Open a short transaction using `jobpilot_app`.
6. Establish HMAC-authenticated transaction-local identity context by setting the payload and HMAC tag with parameterised transaction-local settings.
7. Read account state under the verified identity context.
8. Reject pending-deletion or otherwise blocked accounts, enforced as specified in Section 11.1.
9. Perform authorised user-scoped operations.
10. Commit or roll back.
11. Close the transaction and return the session to the pool safely.

Transactions must not remain open during AI calls, external API requests, email operations or lengthy file processing.

This sequence describes a request that uses one transaction. If a request uses more than one database transaction that touches protected tables (for example, before and after an AI call), steps 5 to 11 repeat for each one. Identity context must be established separately inside every such transaction. Context set in an earlier transaction of the same request, or on the same pooled connection, must never be relied on.

### 6.1 HMAC-authenticated transaction-local identity (U-09)

**Status:** Approved at the architectural level (`DECISIONS.md`, DA-15). **Not implemented.** The canonical encoding, setting names, helper names and argument lists, SQL, grants and key procedures are Stage 3 design items and are not approved. Nothing in this section describes an existing database object.

This replaces the earlier proposal to use an unauthenticated `set_config('app.user_id', verified_user_id, true)` setting as the identity trusted by RLS. That proposal was superseded because the setting is unauthenticated, so any session able to execute SQL as `jobpilot_app` can overwrite it.

Identity lifecycle:

1. FastAPI receives a Supabase bearer token.
2. FastAPI verifies its signature, issuer, audience, expiry and expected claims.
3. FastAPI extracts and validates the authenticated user's UUID.
4. FastAPI generates a canonical identity payload containing:
   - the user UUID;
   - an expiration timestamp;
   - an application-specific purpose/version identifier;
   - a key identifier, to support rotation.
5. FastAPI computes an HMAC-SHA256 tag over the payload.
6. FastAPI opens a short PostgreSQL transaction using `jobpilot_app`.
7. It sets the identity payload and HMAC tag using parameterised transaction-local PostgreSQL settings.
8. A restricted PostgreSQL helper verifies the HMAC before returning an authenticated user UUID.
9. RLS policies use the verified identity helper.
10. The transaction commits or rolls back, and the database session is safely returned to the pool.

Payload requirements:

- The HMAC tag must cover the user UUID, expiry, purpose/version identifier and key identifier. No field may be left unauthenticated.
- Encoding must be canonical and unambiguous: each set of values has exactly one valid encoding, and no two different sets of values share an encoding.
- The purpose/version identifier separates this tag's purpose from any other use of the same key material and allows the format to change in a controlled way.
- User UUIDs must be validated before the tag is computed and again after verification.
- Timestamp precision, maximum lifetime, clock-skew tolerance, length limits and accepted key identifiers must be specified as required by Section 6.8.

### 6.2 HMAC key management

- The algorithm is HMAC-SHA256, a symmetric message authentication code. It is not a digital signature: it shows that a payload came from a holder of the shared key, cannot distinguish between key holders, and provides no non-repudiation.
- FastAPI must obtain its copy of the HMAC key from secure server-side configuration or secret management. The key must never be placed in source control, in frontend environment variables (including any Next.js variable exposed to the browser), or in any response sent to the browser.
- The HMAC secret must never be accessible to `jobpilot_app`.
- There are two copies of the key: the FastAPI copy, used to compute tags, and a database copy, proposed to be held in Supabase Vault, used for verification. Both must be provisioned securely. The secret value must not appear in migration files, migration history, seed data, logs, or source control.
- HMAC is symmetric, so the database copy can compute valid tags as well as verify them. Possession of either copy permits forgery of identity context.
- Key rotation must support an explicitly controlled transition between old and new keys, identified by the key identifier. The procedure must be defined in Stage 3. It must make sure that no valid payload is rejected unexpectedly during the transition and that retired keys stop being accepted.
- Identity payloads and HMAC tags must not be logged by FastAPI, by database statement or parameter logging, or by monitoring tools.

### 6.3 Database verification helper

A restricted PostgreSQL helper verifies the HMAC-authenticated context and returns the authenticated user UUID. RLS policies must obtain identity only through this helper, never by reading the raw custom settings directly.

The proposed design is a function owned by the proposed `jobpilot_identity` role (Section 3.3).

**`SECURITY DEFINER` is not approved, and it must not be assumed to be either necessary or safe.** Section 6.7 explains why keeping the key away from `jobpilot_app` requires some point at which access runs with another role's privileges. `SECURITY DEFINER` is one candidate for that point; it is not a presumed choice. Stage 3 may propose it only with a written justification of why it is necessary and why a non-definer design is insufficient. Any such proposal must specify:

- the function owner and its complete privilege set: role attributes, memberships, schema privileges, and every grant it would need on Vault and `pgcrypto` objects;
- the exact fixed `search_path` value and why it is safe, including how `pg_temp` is handled;
- that every object reference in the function body is fully schema-qualified;
- exactly which roles may execute the function, consistent with the intended `EXECUTE` boundary below.

Whether or not `SECURITY DEFINER` is used, the function must have:

- a fixed, safe `search_path`;
- explicitly qualified object references;
- no unnecessary dynamic SQL;
- no exposure of the HMAC secret: the secret must not be returned, raised in errors or notices, or written to logs;
- explicit `EXECUTE` permissions;
- no PUBLIC `EXECUTE` permission.

**Intended `EXECUTE` boundary.** PostgreSQL evaluates RLS policy expressions with the privileges of the role running the query. If RLS policies call the verifier, `jobpilot_app` must hold `EXECUTE` on it, or every protected query will fail. The intended boundary is:

| Role | `EXECUTE` on the verifier | Reason |
|---|---|---|
| `jobpilot_app` | Granted, if RLS policies call the verifier | Required for policies evaluated in its transactions. `EXECUTE` gives it no Vault or key access. It can only obtain a verified UUID or a fail-closed result for the context set in its own transaction. |
| `jobpilot_owner` | Only if Stage 3 shows it is needed | For example, where forced RLS evaluates policies during owner-executed operations. |
| Verifier owner | Holds it as owner | Ownership. |
| PUBLIC | Excluded | Least privilege. |
| `anon`, `authenticated`, `service_role` | Excluded | No need identified. Any future need requires separate approval. |

No role may obtain `EXECUTE` through inherited membership unless the reviewed design lists it. `jobpilot_app` can call the verifier directly as well as through RLS, so the verifier must behave safely when called directly with arbitrary context:

- It must return only a verified UUID or a fail-closed result.
- It must not reveal which check failed in a way that helps forgery.
- It must never expose the key.

Any key-access object chosen under Section 6.7 must not be executable or readable by `jobpilot_app`.

Verification requirements:

- Missing, malformed, expired or invalid identity context must fail closed. An empty setting value must be treated the same as a missing one.
- The user UUID must be validated.
- The purpose/version identifier must match the expected value, and the key identifier must refer to a key that is currently accepted.
- HMAC tag comparison must use a defensible method that resists timing attacks. Stage 3 must name the method, provide evidence for its timing behaviour (for example, source review of the functions involved, measurement, or both), and document the residual timing risk. Neither ordinary PostgreSQL `bytea` or `text` equality nor comparing HMACs of the two values is assumed to be constant-time. No method may be described as constant-time unless that has been verified.
- The exact Vault access mechanism and the minimum grants for the helper's owner must be validated before implementation. Because SELECT on `vault.decrypted_secrets` may expose every decrypted secret in the project, Stage 3 must establish whether the owner can be restricted to retrieving only the intended HMAC key. It must also identify any indirect paths by which secrets could be exposed. Section 6.7 compares the candidate designs. No design has been demonstrated or approved, and nothing has been granted.

### 6.4 Implementation requirements

The implementation must:

- Set identity for every transaction touching user-owned tables, and establish it before querying protected tables.
- Establish identity context separately in each such transaction, even when several transactions occur during one HTTP request. A transaction must never rely on context set by an earlier transaction in the same request.
- Use transaction-local settings only. Never replace them with session-level identity settings.
- Never depend on a previous pooled connection's identity.
- Use parameterised SQL.
- Avoid arbitrary SQL execution.
- Fail closed when identity is missing or invalid.
- Use explicit user ownership filters in addition to RLS.
- Roll back or close database connections safely before returning them to the pool.

### 6.5 Trust boundary and limitations

HMAC authentication protects against simple identity forgery by changing custom PostgreSQL settings. This holds only while the HMAC key remains inaccessible to the forging party and the process in FastAPI that computes tags is trusted.

It does **not** protect against:

- a fully compromised FastAPI process;
- theft of the HMAC key, from FastAPI's secret store or from the database copy;
- a malicious database administrator;
- all forms of SQL injection or arbitrary SQL execution. In particular, injected SQL running inside a transaction whose identity is already established acts as that user;
- actions performed by a compromised application using a legitimate user's identity.

Short-lived identity context limits the replay window but does not, by itself, provide complete replay prevention. A captured payload and HMAC tag can be reused until the payload expires.

The following are inside the trust boundary and must be treated as able to assert any user's identity:

- the FastAPI process and its secret store;
- any database role able to read the database copy of the key, directly or indirectly. Today that includes any role able to read `vault.decrypted_secrets` (`postgres`, and `service_role` if SQL is executed as that role), plus `jobpilot_identity` if it is later granted access, and any other path Stage 3 identifies;
- Supabase platform administration (`supabase_admin`).

### 6.6 Verified platform capabilities

The following facts were verified against the hosted Supabase PostgreSQL 17.12 project. They describe current state only. No role, grant, function or secret has been created for this design.

- `pgcrypto` version 1.3 is installed in the `extensions` schema.
- `supabase_vault` version 0.3.2 is installed in the `vault` schema.
- `vault.decrypted_secrets` is owned by `supabase_admin`.
- `postgres` has SELECT on `vault.decrypted_secrets` with grant option.
- `service_role` has SELECT on `vault.decrypted_secrets` without grant option.
- Neither `jobpilot_owner` nor `jobpilot_app` currently has direct Vault grants. Indirect access, for example through functions either role can execute, has not been tested.
- The `extensions.hmac` overloads `(bytea, bytea, text)` and `(text, text, text)` exist and are executable by `postgres`.
- Migration 0001 revoked the default PUBLIC `EXECUTE` privilege on functions and procedures created by `jobpilot_owner`, in all schemas. Default privileges apply only to objects created by the role they were defined for. They do not cover functions created by `postgres` or by a future `jobpilot_identity` role, and they do not change existing extension functions such as `extensions.hmac`. Explicit `REVOKE` and `GRANT` statements will therefore be needed for the helper function and for any cryptographic functions it calls.

The availability of `pgcrypto` and `supabase_vault` has been verified. The feasibility of retrieving the HMAC key with appropriately restricted privileges remains unproven and is a Stage 3 design requirement.

`jobpilot_identity` does not exist, and no Vault permission has been granted to any new role.

### 6.7 Vault privilege boundary (Stage 3 design input)

**Status:** Analysis only. No design has been demonstrated, selected or approved. No role, function, view, grant or secret has been created. Vault access has **not** been shown to be safely restricted.

**The problem.** The verifier must read the database copy of the HMAC key. `jobpilot_app` must have no direct or indirect access to that key (Section 3.1). PostgreSQL grants on a table or view apply to the whole object. A SELECT grant on `vault.decrypted_secrets` cannot be limited to one row, so granting it to any role exposes every decrypted secret in the project to that role. Narrowing this by changing Supabase-managed Vault objects, grants or policies is excluded (Section 8).

**PostgreSQL behaviour that shapes the options.** These are general PostgreSQL rules. How they apply to `supabase_vault` 0.3.2 must be confirmed by read-only catalog inspection in Stage 3.

- RLS policy expressions run with the privileges of the role executing the query. A verifier called from a policy therefore runs as `jobpilot_app` unless it runs with another role's privileges.
- A `SECURITY DEFINER` function runs with its owner's privileges. Any other function runs with its caller's privileges.
- For a view that is not `security_invoker`, access to the tables and views it references is checked against the view owner. Functions the view calls are checked against, and run as, the role executing the query, unless those functions are themselves `SECURITY DEFINER`.
- Function and view definitions are readable through the system catalogs, so a key must never be embedded in a definition.

**Consequence.** The verifier is evaluated as `jobpilot_app`, and `jobpilot_app` must not reach the key. So some point between `jobpilot_app` and the key must operate with another role's privileges. The candidates are:

- a function that runs with its owner's privileges (`SECURITY DEFINER`, not approved);
- a view whose references are checked against its owner.

Neither is presumed safe. In addition, `vault.decrypted_secrets` may decrypt through internal Vault functions. If it does, whichever role executes the query may need `EXECUTE` on those functions. Stage 3 must establish whether such `EXECUTE` would let that role decrypt other secrets.

**Candidate designs:**

| Design | How key access is narrowed | What it requires | Residual exposure | Initial assessment |
|---|---|---|---|---|
| V1 — Direct grant: the verifier owner receives SELECT on `vault.decrypted_secrets`, and the verifier selects the HMAC key by name | Only by the verifier's own code | A grant from `postgres`; a verifier that runs with its owner's privileges | The verifier owner can read every Vault secret. Any flaw in the verifier, any future object owned by that role, or anyone able to act as that role can read them all. | Does not meet the goal. Fallback only with explicit owner risk acceptance. |
| V2 — Filtered key view: a view that selects only the HMAC key rows from `vault.decrypted_secrets`, owned by a role that already has Vault access, with SELECT granted only to the verifier owner | Access through the view is checked against the view owner, so the verifier owner sees only the rows the view selects | A new view owned by a Vault-capable role (probably `postgres`), which is a security infrastructure object needing separate approval under DA-16; possibly `EXECUTE` on internal Vault functions for the verifier owner; a verifier that runs with its owner's privileges; confirmed security-barrier behaviour | Depends on whether any required Vault-function `EXECUTE` permits decrypting other secrets. The view owner remains a broadly privileged role. | Promising. Must be demonstrated. |
| V3 — Key-retrieval function: a function owned by a Vault-capable role that runs with its owner's privileges and returns only the named HMAC key, with `EXECUTE` only for the verifier owner | Only the named key is returned to the caller | A second owner-privileged function (`SECURITY DEFINER`, not approved) owned by a broadly privileged role | A flaw in this function runs with that role's broad privileges. It returns key material to its caller by design. | Viable, but adds a second high-privilege boundary. Compare with V2. |
| V4 — Verification view: a view, owned by a role with key access, that computes and returns only the verified user UUID from the transaction-local settings; `jobpilot_app` selects from it | `jobpilot_app` sees only the result column, never the key, and no `SECURITY DEFINER` is used | Because functions in a view run as the querying role, `jobpilot_app` would probably need `EXECUTE` on `extensions.hmac` and on any internal Vault decryption functions | Gives the runtime role a Vault-related privilege, which conflicts with Section 3.1 unless shown harmless. Query planning and error behaviour must be shown not to leak the key. | Exploratory. Acceptable only if any Vault-function privilege is shown to give no access to any secret. |
| V5 — Dedicated key table outside Vault: a table holding only HMAC keys, in a private schema, owned by a security infrastructure role and readable only by the verifier owner | The object contains only HMAC keys, so an object-level grant is exactly scoped | Departure from the proposed Vault storage, which needs an owner decision; a verifier that runs with its owner's privileges | The key is not encrypted by Vault, so it appears in database backups and dumps and is readable by `postgres`. | Viable alternative. It trades Vault's encryption at rest for a precise privilege boundary. |

**Excluded or not recommended:**

- A verifier that runs as `jobpilot_app` and reads the key directly, or any Vault grant to `jobpilot_app`. Both violate Section 3.1.
- Changing Supabase-managed Vault grants, policies or objects. Excluded by Section 8.
- A verifier owned by `postgres`, running with its privileges and callable by `jobpilot_app`. Not recommended: it puts a broadly privileged boundary directly in the runtime's call path, contrary to the narrowly scoped ownership intended by DA-16.
- Asymmetric verification or verification only in FastAPI. Already considered in `DECISIONS.md` §4.1 and not adopted.

**Evidence required before any design is chosen:**

1. Read-only catalog inspection of `vault.decrypted_secrets`, `vault.secrets` and every function they call: definitions, owners, `SECURITY DEFINER` status, and `EXECUTE` and SELECT grants.
2. A determination of what a querying role must hold to obtain a decrypted value, and of whether `EXECUTE` on any internal Vault function alone allows other secrets to be decrypted.
3. A demonstration, on a disposable Vault-capable environment containing at least one unrelated test secret, that the chosen design:
   - returns only the intended key;
   - denies the unrelated secret to the verifier owner;
   - denies `jobpilot_app` all key and secret access, both directly and indirectly.
4. An assessment of indirect exposure paths: catalog definitions, errors and notices, query plans, statement and parameter logging, `pg_stat_statements`, temporary objects, role membership and `SET ROLE` (including `postgres` ADMIN membership), and backups.
5. If no design achieves single-key retrieval, written documentation of the remaining exposure for an explicit owner decision.

### 6.8 Identity-context parameters (Stage 3 requirements)

Stage 3 must specify, justify and test each parameter below. None has been set.

- **Timestamp precision and format.**
  - Use a single representation for the expiry: unit, UTC epoch basis, and integer or fractional form. FastAPI and PostgreSQL must interpret it identically, with no time-zone or locale dependence.
  - Parsing must be strict and reject any other form, such as signs, leading zeros, exponents or whitespace.
  - Behaviour at the exact expiry instant must be defined.
- **Maximum identity-context lifetime.**
  - Set an explicit upper bound on how far in the future an expiry may lie when the context is created.
  - The verifier itself must reject context whose expiry lies further ahead than the current database time plus the maximum lifetime plus the permitted skew. This means a faulty or misconfigured issuer cannot create long-lived context.
  - Context is set per transaction, so the bound should be no longer than the longest legitimate transaction requires. It also bounds the replay window (Section 6.5) and the earliest point at which a retired key can stop being accepted (Section 6.2).
- **Clock-skew tolerance.**
  - Set an explicit, small, documented allowance for clock differences between FastAPI hosts and the database.
  - Decide which database time source the verifier uses (transaction start time or current time) and its effect on longer transactions.
  - State the clock-synchronisation requirement for FastAPI hosts.
  - Skew beyond the tolerance must fail closed.
- **Payload and tag length limits.**
  - Set a maximum byte length for the payload setting, and an exact expected length and encoding for the tag.
  - Set bounds on each field: the UUID is fixed length, and the purpose/version identifier and key identifier are bounded.
  - Over-length or wrong-length values must be rejected before any HMAC computation or key retrieval.
- **Accepted key identifiers.**
  - Define an explicit identifier format, including character set and maximum length.
  - Define the explicit set of identifiers accepted at any time: normally the current key, and during rotation the current and previous keys.
  - Unknown, retired or malformed identifiers must fail closed.
  - The verifier must map an identifier to a key without dynamic SQL or string interpolation.
  - A retired key must stop being accepted once the maximum lifetime plus the permitted skew has passed since its last use for new context.

## 7. RLS and relational ownership

All user-owned tables must have RLS enabled.

`FORCE ROW LEVEL SECURITY` should be used where appropriate after evaluating ownership, migration and operational requirements.

Policies must:

- Fail closed when identity context is missing.
- Obtain the current user only from the verified identity helper (Section 6.3), never from an unverified setting.
- Restrict reads to the current user.
- Restrict inserts to the current user.
- Prevent ownership changes.
- Restrict updates and deletes to the current user.

Use explicit `user_id` filters in application queries.

### Composite ownership

Where appropriate:

Parent table:

`UNIQUE (user_id, id)`

Child reference:

`FOREIGN KEY (user_id, parent_id)`

This prevents cross-user references between related records.

### Isolation tests

Test with the actual runtime role:

- SELECT isolation.
- INSERT ownership.
- UPDATE ownership.
- DELETE isolation.
- Forged user IDs.
- Unauthenticated or tampered identity context, including a raw user ID set without a valid HMAC tag.
- Expired identity context, and context whose expiry exceeds the maximum lifetime plus permitted skew.
- Unknown, retired or malformed key identifier, and wrong purpose/version identifier.
- Over-length or wrong-length payload or tag.
- Multiple transactions within one request: each establishes its own identity context, and a transaction that does not establish it fails closed.
- Pending-deletion or blocked account: every protected transaction is denied (Section 11.1).
- Cross-user foreign-key references.
- Missing identity.
- Invalid identity.
- Rollback.
- Connection-pool reuse.
- Concurrent requests.

## 8. Data API permissions

Keep the Data API enabled initially.

Before creating application tables, verify:

- Schema USAGE.
- Table privileges.
- Sequence privileges.
- Function execution privileges.
- PUBLIC privileges.
- Role inheritance.
- Default privileges.
- Future object permissions.

The private schema must remain unexposed.

Test actual Data API requests using the publishable key.

Do not assume RLS alone prevents access if a role has excessive privileges or bypass capabilities.

Avoid changing Supabase-managed platform grants.

## 9. Supabase Storage

Resume files must use private Supabase Storage.

The access mechanism remains unresolved.

Two options require comparison:

**Option A:** User-scoped Storage operations using the user's JWT.

**Option B:** A FastAPI-controlled file gateway with explicit ownership verification and narrowly scoped privileged operations if required.

Before uploads:

- Approve the access method.
- Verify bucket privacy.
- Implement user ownership authorization.
- Test cross-user download and deletion denial.
- Verify export and deletion behaviour.
- Validate file size, format and processing limits.

A user ID in an object path is not an authorization mechanism.

Do not assume PostgreSQL `auth.uid()` policies automatically apply to direct SQL operations from FastAPI.

## 10. User initialization

After successful Supabase Auth registration/login, an idempotent backend initialization operation should create required application-side records.

It must:

- Be safe to retry.
- Avoid overwriting existing preferences.
- Prevent cross-user initialization.
- Recover from partial failure.

A database trigger is not approved.

## 11. Account deletion

The approved direction is:

1. Mark account pending deletion.
2. Immediately block protected access, including existing valid JWT sessions.
3. Prevent continued application use during cleanup.
4. Clean up Storage and application data.
5. Record retryable cleanup progress.
6. Delete the Supabase Auth identity last.
7. Verify idempotency and cross-user safety.

Exact orchestration remains unresolved.

### 11.1 Enforcement of pending-deletion and blocked status

Requirements:

- Pending-deletion or otherwise blocked status must prevent **every** protected user-data transaction. Enforcement must be structural, not dependent on developers remembering a check in each endpoint.
- The status check must take place inside the same database transaction as the protected operation, under that transaction's verified identity context. A status read in an earlier transaction, an earlier request, or a cache must not be relied on.
- Each transaction of a multi-transaction request, and each transaction of a queued or background task (including retries), must be checked independently.
- Missing or unreadable account state must fail closed. The only exception is a separately designed and reviewed initialization path (Section 10).
- Users must not be able to clear or alter their own pending-deletion or blocked status through ordinary user-scoped access.
- The race between marking an account and transactions already in progress must be handled explicitly, so that no transaction can continue changing user data for longer than the reviewed design allows after the account is marked.
- Side effects outside the database must be preceded by a status check, in the same way AI consent is rechecked (Section 12). These include AI calls, email, Storage operations and other external requests.
- Cleanup of a pending-deletion account (steps 4 and 5 above) must use a separately designed and reviewed path. Ordinary user access must not be reopened to allow cleanup.

### 11.2 Architectural options

| Option | How it enforces status | Strengths | Weaknesses |
|---|---|---|---|
| A — Mandatory central transaction gateway in FastAPI | The only supported way to obtain a user-data database session is one shared component. It verifies the JWT, establishes identity, checks status in the same transaction and only then hands the session to endpoint code. Endpoint code cannot open user-data sessions directly. | One place to implement and test. It can also govern non-database side effects. | Enforced by code structure, not by the database. Code that opens its own connection bypasses it, so automated checks are needed to detect bypass. |
| B — Status enforced by the identity verifier | The verifier treats a pending-deletion or blocked account as having no valid identity, so every RLS-protected query fails closed. | Applies to every query against RLS-protected tables, whatever the endpoint. Consistent with fail-closed design. | The verifier must read account state, adding privileges and per-call cost. The status store needs its own reviewed access path. Cleanup cannot use ordinary identity. It does not cover side effects outside the database or tables without RLS. |
| C — Status condition in each RLS policy | Every policy on a user-owned table also requires the account to be active. | Database-enforced without changing the verifier. | Must be repeated on every table and is easy to omit on a new one, so it needs automated checks (`DECISIONS.md` R-01). Same cleanup issue as B. |
| D — Revocation in Supabase Auth | When deletion starts, the user's Auth sessions are revoked or the user is blocked from signing in. | Stops new tokens and token refresh. | Access tokens already issued can stay valid until they expire, and FastAPI's JWT verification does not consult revocation unless designed to. A complement only. |

A layered combination appears strongest: A as the baseline, B or C as database-level defence in depth, and D as a complement. **No option is approved.** The choice belongs to the U-11 deletion workflow decision.

### 11.3 Unresolved implementation details

- Where account status is stored, which role owns it, and how the gateway, verifier or policies read it without giving `jobpilot_app` the ability to change it in user context.
- The set of statuses (for example active, pending deletion, blocked), and which reviewed process may set or clear each one.
- How concurrency is handled between marking an account and in-flight transactions (for example locking strategy or isolation level), and the maximum permitted window.
- The identity and privileges of the cleanup process (U-04, U-11), and how that path is kept from becoming a general bypass.
- How a first-time user with no account state is initialized without creating a fail-open path (Section 10).
- How blocking covers Storage if user-JWT Storage access (Section 9, Option A) is chosen, since that path does not pass through FastAPI (U-10).
- How queued tasks and retries are blocked when the account is marked after the task was queued.
- How Auth revocation interacts with access-token lifetime and frontend session handling (U-02, U-05).
- Which automated checks prove that every protected route and task uses the gateway (Option A), or that every user-owned table carries the status condition (Option C).
- The performance cost of status checks per transaction or per row.

## 12. AI consent

External AI processing must remain disabled until informed consent is provided.

Before every external transmission:

- Check consent immediately before sending.
- Recheck consent for queued tasks.
- Block tasks when consent has been revoked.
- Send only necessary information.
- Exclude secrets and unnecessary personal information.
- Treat resume and job content as untrusted input.
- Verify generated claims against profile evidence.

Mock AI remains the default.

## 13. Browser security

Before protected dashboard implementation, approve:

- Browser session strategy.
- XSS mitigations.
- Content Security Policy.
- Token handling.
- Session refresh and logout behaviour.

The frontend must never receive database passwords, privileged Supabase credentials, or the HMAC identity key.

## 14. File processing

Resume processing must enforce:

- Upload size limits.
- File type validation.
- Processing timeouts.
- Memory and CPU limits.
- Maximum extracted-text size.
- DOCX decompression limits.
- Safe temporary-file cleanup.
- Rejection of malformed files.
- No execution of macros, scripts or embedded attachments.

TXT files require encoding and content validation rather than relying on magic bytes.

OCR remains deferred.

## 15. Acceptance criteria

Security Foundation completion requires:

1. Restricted runtime role verified.
2. Private schema and permissions verified.
3. RLS policies tested.
4. Composite ownership constraints tested.
5. JWT verification tested.
6. HMAC-authenticated transaction-local identity tested. Valid context resolves. The following all fail closed: missing, malformed, expired, tampered, wrong-purpose and unknown-key context; over-length fields; and expiry beyond the maximum lifetime plus permitted skew. The Section 6.8 parameters are specified and tested.
7. Connection-pool isolation tested.
8. Data API access restrictions verified.
9. Account deletion blocking tested across every protected transaction path. This covers existing valid sessions, each transaction of multi-transaction requests, queued and retried tasks, and accounts marked while a transaction is in flight. Users must be unable to clear their own pending-deletion or blocked status.
10. Storage authorization tested before resume uploads.
11. AI consent controls tested before external AI integration.
12. All relevant automated security tests passing.
13. `jobpilot_app` verified unable to read Vault secrets or the HMAC key, directly, through role membership, or indirectly through any function it can execute.
14. Identity-verification function ownership, `search_path`, and `EXECUTE` grants verified against the boundary in Section 6.3: `jobpilot_app` granted where RLS requires it, with no PUBLIC `EXECUTE` and no API-role `EXECUTE`. Key rotation transition tested.
15. HMAC tag comparison method, its timing evidence and its residual timing risk documented and reviewed. Vault access for the helper's owner shown to be limited as approved in Stage 3, using a design selected and demonstrated under Section 6.7, with indirect exposure paths assessed.

**Status:** Design proposal. The identity-context architecture (Section 6) is approved at the architectural level only, and the role separation in Section 3.2 follows approved direction DA-16. No implementation or database changes are authorized by this document alone.

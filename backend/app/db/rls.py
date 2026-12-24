"""PostgreSQL Row-Level Security definitions (enterprise Q-01, second layer).

Shared by migration ``f2b3c4d5e6a7`` and ``app.cli.db_roles`` so that a
restored database or a newly provisioned server gets exactly the same grants.

Roles
-----
* Owner / migration role: owns the schema (in the Docker image this is
  ``POSTGRES_USER``, a superuser). Runs Alembic and the admin CLIs. Superusers
  bypass RLS: never give these credentials to the running backend.
* ``bus_app_runtime`` (NOLOGIN group, created by the migration): DML on the
  business tables only. Not an owner, NOSUPERUSER, NOBYPASSRLS, NOCREATEROLE,
  NOCREATEDB. No TRUNCATE (TRUNCATE ignores RLS), no DDL, no REFERENCES or
  TRIGGER, only SELECT/INSERT on ``audit_logs`` (no API deletes audit rows).
* The backend logs in as a LOGIN role that is a member of
  ``bus_app_runtime`` (``python -m app.cli.db_roles ensure-runtime-login``).

Tenant context
--------------
Policies compare ``organization_id`` with ``app_current_org()``, which reads
the transaction-local setting ``app.organization_id``. The backend sets it
with ``set_config(..., true)`` at the start of every transaction from the
signed-in account (``app.core.tenancy``); it disappears at COMMIT/ROLLBACK, so
a pooled connection never carries it into the next request. Without it,
``app_current_org()`` raises instead of matching nothing.

What this does and does not protect against: end users never send SQL, and
the value is a bound UUID parameter taken from the database user row, so they
cannot choose it. RLS catches application bugs (a missing filter, a raw query,
a wrong join). It does NOT stop an attacker who can already run arbitrary SQL
as the runtime role (SQL injection): such SQL could call ``set_config``
itself. That risk is handled by parameterised queries only, and limited by the
runtime role's privileges (no DDL, no TRUNCATE, cannot disable RLS, cannot
become the owner).
"""

RUNTIME_GROUP = "bus_app_runtime"
CONTEXT_SETTING = "app.organization_id"

# Tables with organization_id: full DML for the runtime role, except audit_logs.
TENANT_TABLES = (
    "users", "customers", "drivers", "driver_applications", "vehicles", "bookings",
    "trips", "trip_stops", "schedules", "price_rules", "payments", "refunds",
    "incidents", "maintenance", "audit_logs", "branches",
)
APPEND_ONLY_TABLES = frozenset({"audit_logs"})
POLICY_NAME = "tenant_isolation"

CREATE_GROUP_ROLE = f"""
DO $$
BEGIN
    IF NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = '{RUNTIME_GROUP}') THEN
        CREATE ROLE {RUNTIME_GROUP} NOLOGIN NOSUPERUSER NOBYPASSRLS NOCREATEDB NOCREATEROLE NOREPLICATION NOINHERIT;
    END IF;
END $$;
"""

CURRENT_ORG_FUNCTION = f"""
CREATE OR REPLACE FUNCTION public.app_current_org() RETURNS uuid
LANGUAGE plpgsql STABLE PARALLEL SAFE
SET search_path = pg_catalog
AS $$
DECLARE
    v text := current_setting('{CONTEXT_SETTING}', true);
BEGIN
    IF v IS NULL OR v = '' THEN
        RAISE EXCEPTION 'tenant context is not set' USING ERRCODE = '42501';
    END IF;
    RETURN v::uuid;
END
$$;
"""

# Narrow lookups needed before the organization is known. SECURITY DEFINER:
# they run as the owner (RLS does not apply) and return one id only.
LOOKUP_FUNCTIONS = {
    "app_org_for_email(text)": """
CREATE OR REPLACE FUNCTION public.app_org_for_email(p_email text) RETURNS uuid
LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = pg_catalog, public
AS $$ SELECT organization_id FROM public.users WHERE lower(email) = lower(p_email) LIMIT 1 $$;
""",
    "app_org_for_user(uuid)": """
CREATE OR REPLACE FUNCTION public.app_org_for_user(p_user uuid) RETURNS uuid
LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = pg_catalog, public
AS $$ SELECT organization_id FROM public.users WHERE id = p_user $$;
""",
    "app_org_for_code(text)": """
CREATE OR REPLACE FUNCTION public.app_org_for_code(p_code text) RETURNS uuid
LANGUAGE sql STABLE SECURITY DEFINER
SET search_path = pg_catalog, public
AS $$ SELECT id FROM public.organizations WHERE code = p_code AND is_active $$;
""",
}


def policy_statements():
    """Enable + force RLS and (re)create the policies. Idempotent."""
    out = []
    for table in TENANT_TABLES:
        out += [
            f"ALTER TABLE public.{table} ENABLE ROW LEVEL SECURITY",
            f"ALTER TABLE public.{table} FORCE ROW LEVEL SECURITY",
            f"DROP POLICY IF EXISTS {POLICY_NAME} ON public.{table}",
            f"CREATE POLICY {POLICY_NAME} ON public.{table} AS PERMISSIVE FOR ALL TO PUBLIC "
            f"USING (organization_id = public.app_current_org()) "
            f"WITH CHECK (organization_id = public.app_current_org())",
        ]
    out += [
        "ALTER TABLE public.organizations ENABLE ROW LEVEL SECURITY",
        "ALTER TABLE public.organizations FORCE ROW LEVEL SECURITY",
        f"DROP POLICY IF EXISTS {POLICY_NAME} ON public.organizations",
        f"CREATE POLICY {POLICY_NAME} ON public.organizations AS PERMISSIVE FOR ALL TO PUBLIC "
        f"USING (id = public.app_current_org()) WITH CHECK (id = public.app_current_org())",
    ]
    return out


def grant_statements():
    """Privileges of the runtime group. Idempotent; re-run after a restore made
    with --no-privileges (scripts/db-restore.ps1 default)."""
    out = [f"GRANT USAGE ON SCHEMA public TO {RUNTIME_GROUP}"]
    for table in TENANT_TABLES:
        out.append(f"REVOKE ALL ON public.{table} FROM {RUNTIME_GROUP}")
        privileges = "SELECT, INSERT" if table in APPEND_ONLY_TABLES else "SELECT, INSERT, UPDATE, DELETE"
        out.append(f"GRANT {privileges} ON public.{table} TO {RUNTIME_GROUP}")
    out += [
        f"REVOKE ALL ON public.organizations FROM {RUNTIME_GROUP}",
        f"GRANT SELECT ON public.organizations TO {RUNTIME_GROUP}",
        f"GRANT UPDATE (name, updated_at) ON public.organizations TO {RUNTIME_GROUP}",
        f"REVOKE ALL ON public.alembic_version FROM {RUNTIME_GROUP}",
    ]
    for signature in LOOKUP_FUNCTIONS:
        out.append(f"REVOKE ALL ON FUNCTION public.{signature} FROM PUBLIC")
        out.append(f"GRANT EXECUTE ON FUNCTION public.{signature} TO {RUNTIME_GROUP}")
    return out


def install_statements():
    return [CREATE_GROUP_ROLE, CURRENT_ORG_FUNCTION, *LOOKUP_FUNCTIONS.values(),
            *policy_statements(), *grant_statements()]

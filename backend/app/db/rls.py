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
# Each migration that adds tenant tables installs RLS for its own tables only
# (it passes its frozen list), so an old migration never touches a table that
# does not exist yet at its revision. ``apply-grants`` uses the full list.
CORE_TENANT_TABLES = (  # migration f2b3c4d5e6a7
    "users", "customers", "drivers", "driver_applications", "vehicles", "bookings",
    "trips", "trip_stops", "schedules", "price_rules", "payments", "refunds",
    "incidents", "maintenance", "audit_logs", "branches",
)
SHARED_RIDE_TABLES = (  # migration b5c7d9e1f3a5 (Smart Mobility Phase B)
    "stops", "routes", "route_stops", "route_fares", "ride_trips", "ride_trip_stops",
    "ride_bookings", "ride_seat_segments",
)
LIVE_TRIP_TABLES = ("ride_trip_locations",)  # migration c9d1e3f5a7b9 (Phase C)
FLEET_DOCUMENT_TABLES = ("vehicle_documents",)  # migration d1e3f5a7b9c1 (SM-D1)
PROFILE_TABLES = ("vehicle_profiles", "driver_profiles")  # migration e3f5a7b9c1d3 (SM-D2)
REVIEW_TABLES = ("reviews",)  # migration f5a7b9c1d3e5 (SM-E2)
BLOG_TABLES = ("blog_categories", "blog_posts", "blog_bookmarks")  # migration a7b9c1d3e5f7 (SM-F1)
VEHICLE_COST_TABLES = ("vehicle_costs",)  # migration b9c1d3e5f7a9 (ERP-1)
SOCIAL_TABLES = ("operator_follows", "social_trip_likes", "social_trip_saves", "social_comments",
                 "social_reports", "notifications")  # migration b2d4f6a8c0e2 (Social Mobility)
GUEST_BOOKING_TABLES = ("ride_guest_bookings",)  # migration c4e6a8b0d2f4 (guest booking)
TENANT_TABLES = (CORE_TENANT_TABLES + SHARED_RIDE_TABLES + LIVE_TRIP_TABLES + FLEET_DOCUMENT_TABLES
                 + PROFILE_TABLES + REVIEW_TABLES + BLOG_TABLES
                 + VEHICLE_COST_TABLES + SOCIAL_TABLES + GUEST_BOOKING_TABLES)
# Columns of organizations the runtime role may update (company settings).
CORE_ORGANIZATION_UPDATE_COLUMNS = ("name", "updated_at")
ORGANIZATION_UPDATE_COLUMNS = CORE_ORGANIZATION_UPDATE_COLUMNS + ("ride_customer_cancel_cutoff_minutes",)
APPEND_ONLY_TABLES = frozenset({"audit_logs", "ride_trip_locations"})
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


def policy_statements(tables=None, *, include_organizations=True):
    """Enable + force RLS and (re)create the policies. Idempotent."""
    out = []
    for table in TENANT_TABLES if tables is None else tables:
        out += [
            f"ALTER TABLE public.{table} ENABLE ROW LEVEL SECURITY",
            f"ALTER TABLE public.{table} FORCE ROW LEVEL SECURITY",
            f"DROP POLICY IF EXISTS {POLICY_NAME} ON public.{table}",
            f"CREATE POLICY {POLICY_NAME} ON public.{table} AS PERMISSIVE FOR ALL TO PUBLIC "
            f"USING (organization_id = public.app_current_org()) "
            f"WITH CHECK (organization_id = public.app_current_org())",
        ]
    if not include_organizations:
        return out
    out += [
        "ALTER TABLE public.organizations ENABLE ROW LEVEL SECURITY",
        "ALTER TABLE public.organizations FORCE ROW LEVEL SECURITY",
        f"DROP POLICY IF EXISTS {POLICY_NAME} ON public.organizations",
        f"CREATE POLICY {POLICY_NAME} ON public.organizations AS PERMISSIVE FOR ALL TO PUBLIC "
        f"USING (id = public.app_current_org()) WITH CHECK (id = public.app_current_org())",
    ]
    return out


def grant_statements(tables=None, *, organization_columns=None, include_shared=True):
    """Privileges of the runtime group. Idempotent; re-run after a restore made
    with --no-privileges (scripts/db-restore.ps1 default)."""
    out = [f"GRANT USAGE ON SCHEMA public TO {RUNTIME_GROUP}"]
    for table in TENANT_TABLES if tables is None else tables:
        out.append(f"REVOKE ALL ON public.{table} FROM {RUNTIME_GROUP}")
        privileges = "SELECT, INSERT" if table in APPEND_ONLY_TABLES else "SELECT, INSERT, UPDATE, DELETE"
        out.append(f"GRANT {privileges} ON public.{table} TO {RUNTIME_GROUP}")
    if not include_shared:
        return out
    columns = ", ".join(ORGANIZATION_UPDATE_COLUMNS if organization_columns is None else organization_columns)
    out += [
        f"REVOKE ALL ON public.organizations FROM {RUNTIME_GROUP}",
        f"GRANT SELECT ON public.organizations TO {RUNTIME_GROUP}",
        f"GRANT UPDATE ({columns}) ON public.organizations TO {RUNTIME_GROUP}",
        f"REVOKE ALL ON public.alembic_version FROM {RUNTIME_GROUP}",
    ]
    for signature in LOOKUP_FUNCTIONS:
        out.append(f"REVOKE ALL ON FUNCTION public.{signature} FROM PUBLIC")
        out.append(f"GRANT EXECUTE ON FUNCTION public.{signature} TO {RUNTIME_GROUP}")
    return out


def install_statements(tables=None, organization_columns=None):
    """Everything, for ``tables`` (default: all tenant tables)."""
    return [CREATE_GROUP_ROLE, CURRENT_ORG_FUNCTION, *LOOKUP_FUNCTIONS.values(),
            *policy_statements(tables), *grant_statements(tables, organization_columns=organization_columns)]

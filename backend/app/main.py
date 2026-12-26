import sys

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse

from app.core.access_log import install_access_log_filter
from app.core.config import settings
from app.core import errors
from app.core.startup import check_database_role, check_schema, initialize_audit
from app.core.workers import check_single_worker
from app.api.v1.router import api_router
from app.db.session import engine

# TASK 27 Phase 9: keep query strings (search terms with phone numbers or
# e-mails) out of Uvicorn's access log; see app/core/access_log.py.
install_access_log_filter()

app = FastAPI(
    title=settings.APP_NAME,
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    docs_url=f"{settings.API_V1_STR}/docs",
    redoc_url=f"{settings.API_V1_STR}/redoc",
)

# SM-K: 409/422 keep their detail and gain a stable code and a Vietnamese message.
errors.install(app)

# CORS
app.add_middleware(
    CORSMiddleware,
    allow_origins=settings.BACKEND_CORS_ORIGINS,
    allow_credentials=False,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Root health
@app.get("/health")
def root_health():
    return {"status": "ok", "service": "ai-smart-bus-backend"}


# Convenience alias for the Swagger UI served under the API prefix.
@app.get("/docs", include_in_schema=False)
def docs_redirect():
    return RedirectResponse(url=f"{settings.API_V1_STR}/docs")


# API v1
app.include_router(api_router, prefix=settings.API_V1_STR)


@app.on_event("startup")
async def startup_event():
    # TASK 26 (ISSUE-04): AI state is per process; warn when more than one worker runs.
    app.state.worker_count = check_single_worker(sys.argv)
    # Audit trail (D-16), TASK 27: production waits for the database and refuses
    # to start if it stays unreachable or the audit trail cannot be enabled;
    # development keeps starting with a warning (see app/core/startup.py).
    app.state.audit_enabled = initialize_audit(
        engine,
        settings.APP_ENV,
        attempts=settings.DB_STARTUP_MAX_ATTEMPTS,
        delay=settings.DB_STARTUP_RETRY_SECONDS,
    )
    if app.state.audit_enabled:
        app.state.schema_current = check_schema(engine, settings.APP_ENV)
    # Enterprise Q-01: production never serves as a role that bypasses RLS
    # (initialize_audit has already refused to start without a database there).
    if app.state.audit_enabled:
        app.state.rls_enforced = check_database_role(engine, settings.APP_ENV)

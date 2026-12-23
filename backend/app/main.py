import sys

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import RedirectResponse
from sqlalchemy import text

from app.core.config import settings
from app.core.workers import check_single_worker
from app.api.v1.router import api_router
from app.db.session import engine
from app.services.audit import configure_audit

app = FastAPI(
    title=settings.APP_NAME,
    openapi_url=f"{settings.API_V1_STR}/openapi.json",
    docs_url=f"{settings.API_V1_STR}/docs",
    redoc_url=f"{settings.API_V1_STR}/redoc",
)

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
    try:
        with engine.connect() as conn:
            conn.execute(text("SELECT 1"))
    except Exception:
        return
    # Audit trail (D-16): enabled when the audit_logs table exists; production
    # refuses to start without it (see app/services/audit.py).
    configure_audit(engine, settings.APP_ENV)

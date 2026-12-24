# AI Smart Bus backend - production image (TASK 27).
# TASK 28: built and run locally on Docker Desktop (docs/deployment/TASK_28_DOCKER_RUNTIME_REPORT.md); not yet on a Linux server.
#
# - Python 3.11 (the version the project runs and tests on).
# - Dependencies from requirements.txt only, installed in a builder stage.
# - No .env, no tests, no secrets in the image (see .dockerignore); all
#   configuration comes from the environment at run time.
# - Runs as an unprivileged user, ONE Uvicorn worker (AI state is per process,
#   TASK 26 ISSUE-04), no reload, no debug.
# - Never runs Alembic on start: migrations are a separate, manual step after a
#   backup (docs/deployment/PRODUCTION_DEPLOYMENT.md).

FROM python:3.11-slim-bookworm AS builder
ENV PIP_NO_CACHE_DIR=1 \
    PIP_DISABLE_PIP_VERSION_CHECK=1
RUN python -m venv /opt/venv
ENV PATH="/opt/venv/bin:$PATH"
COPY requirements.txt /tmp/requirements.txt
RUN pip install --require-virtualenv -r /tmp/requirements.txt

FROM python:3.11-slim-bookworm AS runtime
ENV PYTHONDONTWRITEBYTECODE=1 \
    PYTHONUNBUFFERED=1 \
    PATH="/opt/venv/bin:$PATH" \
    APP_ENV=production \
    # Trust X-Forwarded-For / X-Forwarded-Proto only from the Nginx proxy.
    # docker-compose.prod.yml gives the proxy a fixed address and sets this;
    # the default trusts nobody but loopback.
    FORWARDED_ALLOW_IPS=127.0.0.1
RUN groupadd --system --gid 10001 app \
    && useradd --system --uid 10001 --gid app --home-dir /app --shell /usr/sbin/nologin app
COPY --from=builder /opt/venv /opt/venv
WORKDIR /app
COPY --chown=root:root app ./app
COPY --chown=root:root alembic ./alembic
COPY --chown=root:root alembic.ini ./alembic.ini
COPY --chown=root:root docker/healthcheck.py /usr/local/bin/healthcheck.py
USER app
EXPOSE 8000
# Healthy only when the API answers AND reports the database as connected.
HEALTHCHECK --interval=30s --timeout=5s --start-period=30s --retries=3 \
    CMD ["python", "/usr/local/bin/healthcheck.py"]
CMD ["uvicorn", "app.main:app", "--host", "0.0.0.0", "--port", "8000", "--workers", "1", "--proxy-headers", "--no-server-header", "--log-level", "info"]

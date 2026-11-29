import os
import secrets

# Tests must never depend on a developer or production secret. This value is
# generated for the test process only and is supplied through the environment
# configuration consumed by app.core.config.
os.environ["APP_ENV"] = "test"
os.environ["SECRET_KEY"] = secrets.token_urlsafe(48)
os.environ["BACKEND_CORS_ORIGINS"] = (
    '["http://localhost:3000","http://127.0.0.1:3000"]'
)

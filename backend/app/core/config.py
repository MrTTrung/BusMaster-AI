import json
from typing import Any, List, Optional

from pydantic import Field, field_validator, model_validator
from pydantic_settings import BaseSettings
from sqlalchemy.engine import make_url

DEFAULT_DEV_CORS_ORIGINS = [
    "http://localhost:3000",
    "http://127.0.0.1:3000",
]

# TASK 27: the only APP_ENV values the code knows. Anything else (a typo such
# as "prod") used to be treated silently as a non-production environment.
ALLOWED_APP_ENVS = frozenset({"development", "test", "production"})

# SM-K-Q3: what this deployment is, set by the deployment (not guessed from
# APP_ENV). "production" is the real business: demo organizations never exist
# or operate there. "staging" may run APP_ENV=production and still host demo
# organizations. Unset: production when APP_ENV=production, otherwise local.
ALLOWED_DEPLOYMENT_ENVIRONMENTS = frozenset({"local", "staging", "production"})

# Well-known database passwords refused in production (TASK 27).
INSECURE_DB_PASSWORDS = frozenset(
    {"", "postgres", "password", "changeme", "change-me", "admin", "root", "secret", "123456"}
)

INSECURE_SECRET_KEY_VALUES = frozenset(
    {
        "change-me-in-production",
        "change-me",
        "changeme",
        "changemeplease",
        "secret",
        "secret-key",
        "insecure-secret-key",
    }
)


class Settings(BaseSettings):
    APP_NAME: str = "AI Smart Bus"
    APP_ENV: str = "development"
    # Enterprise Q-01: organization that public endpoints (sign-up) write to.
    # Signed-in requests always use the account's own organization.
    PUBLIC_ORGANIZATION_CODE: str = "default"
    DEPLOYMENT_ENVIRONMENT: Optional[str] = None  # SM-K-Q3: local | staging | production
    API_V1_STR: str = "/api/v1"
    # Secrets (TASK 27): repr=False keeps them out of repr(settings) and logs.
    SECRET_KEY: str = Field(..., repr=False)
    ACCESS_TOKEN_EXPIRE_MINUTES: int = 30
    REFRESH_TOKEN_EXPIRE_DAYS: int = 7

    # Failed-login throttling (app/core/rate_limit.py). 0 disables a limit.
    LOGIN_MAX_FAILURES: int = 5
    LOGIN_MAX_FAILURES_PER_IP: int = 50
    LOGIN_FAILURE_WINDOW_SECONDS: int = 900

    # Smart Mobility Live Trip (Phase C). Technical settings, not business rules:
    # a position older than LOCATION_STALE_SECONDS is shown as STALE; a device
    # clock up to LOCATION_FUTURE_TOLERANCE_SECONDS ahead of the server is accepted.
    LOCATION_STALE_SECONDS: int = 120
    LOCATION_FUTURE_TOLERANCE_SECONDS: int = 30
    # Social Mobility anti-spam (technical settings, SOC-A5; not business rules).
    SOCIAL_COMMENT_MAX_PER_WINDOW: int = 10
    SOCIAL_COMMENT_WINDOW_SECONDS: int = 300
    # Comment reports per account, counted apart from comments (SOC-A5, approved 2026-12-28)
    SOCIAL_REPORT_MAX_PER_WINDOW: int = 10
    SOCIAL_REPORT_WINDOW_SECONDS: int = 600
    # Guest booking (services/mobility/guest.py). Technical anti-abuse limits, not business rules; 0 disables a
    # limit. GUEST_BOOKING_ENABLED=false stops new guest bookings at once (lookup keeps working).
    GUEST_BOOKING_ENABLED: bool = True
    GUEST_BOOKING_MAX_SEATS: int = Field(5, ge=1, le=20)
    GUEST_BOOKING_MAX_PER_IP: int = 10
    GUEST_BOOKING_MAX_PER_PHONE: int = 5
    GUEST_BOOKING_WINDOW_SECONDS: int = 3600
    GUEST_LOOKUP_MAX_FAILURES: int = 5  # per IP and code
    GUEST_LOOKUP_MAX_FAILURES_PER_IP: int = 20
    GUEST_LOOKUP_WINDOW_SECONDS: int = 900
    # DEMO network (services/social/network.py): comma-separated codes of demo organizations
    # shown together on the demo site. Empty: off. Ignored on a production deployment.
    DEMO_NETWORK_ORGANIZATION_CODES: str = ""
    # Automatic activity of the demo companies (app/cli/demo_activity.py loop): staging only, off by default.
    DEMO_ACTIVITY_ENABLED: bool = False
    DEMO_ACTIVITY_INTERVAL_SECONDS: int = Field(600, ge=60, le=86400)
    DEMO_ACTIVITY_HORIZON_DAYS: int = Field(3, ge=1, le=7)
    DEMO_ACTIVITY_TRIPS_PER_DAY: int = Field(6, ge=1, le=12)  # demo-busmaster
    DEMO_ACTIVITY_PARTNER_TRIPS_PER_DAY: int = Field(2, ge=1, le=6)  # each partner company
    DEMO_ACTIVITY_MAX_NEW_TRIPS: int = Field(12, ge=1, le=50)  # per company and run

    POSTGRES_SERVER: str = "localhost"
    POSTGRES_USER: str = "postgres"
    POSTGRES_PASSWORD: str = Field("postgres", repr=False)
    POSTGRES_DB: str = "ai_smart_bus"
    POSTGRES_PORT: int = 5432
    DATABASE_URL: Optional[str] = Field(None, repr=False)
    # TASK 27: at start-up production waits for the database this many times,
    # this many seconds apart, then refuses to start (audit trail, D-16).
    # Development and test try once. Technical settings, not business rules.
    DB_STARTUP_MAX_ATTEMPTS: int = 10
    DB_STARTUP_RETRY_SECONDS: float = 3.0

    BACKEND_CORS_ORIGINS: List[str] = DEFAULT_DEV_CORS_ORIGINS

    # AI assistant (TASK 17). Provider chosen by the project owner: Google Gemini.
    # The key is read from the environment only; it is never logged or returned.
    # When AI_API_KEY is empty the AI endpoints answer 503 instead of faking output.
    AI_PROVIDER: str = "gemini"
    AI_API_KEY: Optional[str] = Field(None, repr=False)
    # TASK 26: the model the project runs and validated (TASK 25). One source:
    # every call uses settings.AI_MODEL. gemini-2.5-flash is deprecated by Google
    # (shutdown 2026-12-01, requests are routed to gemini-3.5-flash-lite).
    # Changing the model is an owner decision; set AI_MODEL in .env, not here.
    AI_MODEL: str = "gemini-3.5-flash-lite"
    AI_API_BASE_URL: str = "https://generativelanguage.googleapis.com/v1beta"
    # TASK 23: one provider call waits at most this long (a transient 500/503
    # is retried once, so a request can take about twice as long).
    AI_TIMEOUT_SECONDS: float = 30.0

    # AI token limits (TASK 23, cost control; technical settings, not business
    # rules). Output tokens cap the visible answer; the thinking budget caps the
    # model's hidden reasoning (Gemini thinkingConfig.thinkingBudget, billed
    # as output). A negative budget leaves the provider default (not capped).
    # The prompt limit is checked before any provider call.
    AI_MAX_OUTPUT_TOKENS: int = 2048
    AI_THINKING_BUDGET: int = 512
    AI_MAX_PROMPT_CHARS: int = 24000

    # Identical AI request from the same user within this many seconds reuses
    # the first answer instead of paying for a second provider call (double
    # click, client retry). Concurrent identical requests share one call.
    # 0 disables it.
    AI_DEDUP_TTL_SECONDS: int = 120

    # Public registration throttling per client IP (TASK 21; security setting,
    # not a business rule). 0 disables the limit.
    REGISTER_MAX_PER_IP: int = 10
    REGISTER_WINDOW_SECONDS: int = 3600

    # AI cost/abuse controls (TASK 20). Every request to an endpoint that may
    # call the LLM counts, per authenticated user, in a sliding window.
    # 0 disables the limit. These are security settings, not business rules.
    AI_MAX_REQUESTS_PER_USER: int = 30
    AI_RATE_LIMIT_WINDOW_SECONDS: int = 600
    # TASK 23: the same requests also count per client IP (peer address, like
    # the login limiter), so many accounts behind one address share a ceiling.
    AI_MAX_REQUESTS_PER_IP: int = 120

    # TASK 24 voice input. Server-side transcription sends recorded audio to
    # the AI provider and costs tokens, so it is off unless enabled here
    # (owner decision 2026-12-23). The browser Web Speech API needs no backend.
    # The duration cap applies to both the browser recorder and the server.
    AI_VOICE_SERVER_STT_ENABLED: bool = False
    AI_VOICE_MAX_SECONDS: int = 60

    # TASK 24 document intelligence (technical limits, not business rules).
    # Files are parsed in memory and kept for AI_DOC_TTL_SECONDS at most.
    AI_DOC_MAX_BYTES: int = 5 * 1024 * 1024
    AI_DOC_MAX_PAGES: int = 50
    AI_DOC_MAX_ROWS: int = 5000
    AI_DOC_MAX_CHARS: int = 400_000
    AI_DOC_CONTEXT_CHARS: int = 12_000
    AI_DOC_TTL_SECONDS: int = 1800
    AI_DOC_MAX_PER_USER: int = 5
    AI_DOC_ZIP_MAX_UNCOMPRESSED: int = 50 * 1024 * 1024
    AI_DOC_ZIP_MAX_RATIO: int = 100
    AI_IMAGE_MAX_PIXELS: int = 40_000_000

    # TASK 24 conversation memory and confirmed actions (process memory only;
    # D-15 storage is not approved).
    AI_CONVERSATION_TTL_SECONDS: int = 1800
    AI_CONVERSATION_MAX_TURNS: int = 20
    AI_CONVERSATION_CONTEXT_TURNS: int = 6
    AI_CONVERSATION_MAX_PER_USER: int = 5
    AI_ACTION_TTL_SECONDS: int = 600

    # Vehicle recommendation scoring (TASK 20). PROPOSED defaults, not an
    # approved business policy: they only order candidates that already pass
    # every hard rule. Relative weights; 0 switches a criterion off.
    AI_SCORE_WEIGHT_CAPACITY_FIT: int = 50
    AI_SCORE_WEIGHT_DOCUMENTS: int = 30
    AI_SCORE_WEIGHT_PREFERENCE: int = 20

    @field_validator("APP_ENV")
    @classmethod
    def validate_app_env(cls, value: str) -> str:
        normalized = value.strip().lower()
        if normalized not in ALLOWED_APP_ENVS:
            raise ValueError(
                "APP_ENV must be one of: development, test, production"
            )
        return normalized

    @field_validator("DEPLOYMENT_ENVIRONMENT")
    @classmethod
    def validate_deployment_environment(cls, value: Optional[str]) -> Optional[str]:
        if value is None or not value.strip():
            return None
        normalized = value.strip().lower()
        if normalized not in ALLOWED_DEPLOYMENT_ENVIRONMENTS:
            raise ValueError("DEPLOYMENT_ENVIRONMENT must be one of: local, staging, production")
        return normalized

    @property
    def deployment_environment(self) -> str:
        """Effective deployment (SM-K-Q3); unset means production when APP_ENV=production."""
        if self.DEPLOYMENT_ENVIRONMENT:
            return self.DEPLOYMENT_ENVIRONMENT
        return "production" if self.APP_ENV == "production" else "local"

    @property
    def demo_allowed(self) -> bool:
        """Demo organizations may exist and operate everywhere except a production deployment."""
        return self.deployment_environment != "production"

    @field_validator("SECRET_KEY")
    @classmethod
    def validate_secret_key(cls, value: str) -> str:
        normalized = value.strip()
        if not normalized:
            raise ValueError("SECRET_KEY must not be empty")
        if normalized.lower() in INSECURE_SECRET_KEY_VALUES:
            raise ValueError("SECRET_KEY is a known insecure placeholder")
        if len(normalized) < 32:
            raise ValueError("SECRET_KEY must be at least 32 characters")
        return normalized

    @field_validator("BACKEND_CORS_ORIGINS", mode="before")
    @classmethod
    def parse_cors_origins(cls, value: Any) -> Any:
        if isinstance(value, str):
            raw = value.strip()
            if not raw:
                return []
            if raw.startswith("["):
                try:
                    parsed = json.loads(raw)
                except json.JSONDecodeError as exc:
                    raise ValueError("BACKEND_CORS_ORIGINS is not valid JSON") from exc
                if not isinstance(parsed, list):
                    raise ValueError("BACKEND_CORS_ORIGINS must be a list")
                values = parsed
            else:
                values = [item.strip() for item in raw.split(",")]
        elif isinstance(value, (list, tuple, set)):
            values = list(value)
        else:
            return value

        cleaned: List[str] = []
        for origin in values:
            if not isinstance(origin, str):
                raise ValueError("BACKEND_CORS_ORIGINS entries must be strings")
            normalized = origin.strip().rstrip("/")
            if normalized and normalized not in cleaned:
                cleaned.append(normalized)
        return cleaned

    @field_validator("DATABASE_URL", mode="before")
    @classmethod
    def assemble_db_connection(cls, v: Optional[str], info) -> Any:
        if isinstance(v, str):
            return v
        values = info.data
        return (
            f"postgresql+psycopg://{values.get('POSTGRES_USER')}:{values.get('POSTGRES_PASSWORD')}"
            f"@{values.get('POSTGRES_SERVER')}:{values.get('POSTGRES_PORT')}/{values.get('POSTGRES_DB')}"
        )

    @model_validator(mode="after")
    def validate_environment(self) -> "Settings":
        environment = self.APP_ENV.strip().lower()
        deployment = self.DEPLOYMENT_ENVIRONMENT
        # SM-K-Q3: only staging may differ from APP_ENV; a contradiction stops the start.
        if deployment == "production" and environment != "production":
            raise ValueError("DEPLOYMENT_ENVIRONMENT=production requires APP_ENV=production")
        if deployment == "local" and environment == "production":
            raise ValueError("APP_ENV=production cannot run as DEPLOYMENT_ENVIRONMENT=local (use staging or production)")
        if environment == "production":
            if "BACKEND_CORS_ORIGINS" not in self.model_fields_set:
                raise ValueError(
                    "BACKEND_CORS_ORIGINS must be explicitly configured in production"
                )
            if "*" in self.BACKEND_CORS_ORIGINS:
                raise ValueError("Wildcard CORS origins are not allowed in production")
            # TASK 27: never fall back to the development default credentials.
            if "DATABASE_URL" in self.model_fields_set:
                try:
                    password = make_url(self.DATABASE_URL or "").password or ""
                except Exception as exc:
                    raise ValueError("DATABASE_URL is not a valid database URL") from exc
            elif "POSTGRES_PASSWORD" in self.model_fields_set:
                password = self.POSTGRES_PASSWORD
            else:
                raise ValueError(
                    "POSTGRES_PASSWORD (or DATABASE_URL) must be explicitly configured in production"
                )
            if password.strip().lower() in INSECURE_DB_PASSWORDS:
                raise ValueError("The database password is empty or a well-known default")
        return self

    class Config:
        env_file = ".env"
        case_sensitive = True
        # TASK 27: validation errors never echo the rejected value (it may be a secret).
        hide_input_in_errors = True


settings = Settings()

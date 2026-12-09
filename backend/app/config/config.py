"""Centralized configuration using Pydantic Settings (v2)."""

from pathlib import Path
from typing import Optional

from pydantic import Field, HttpUrl, RedisDsn, SecretStr, field_validator
from pydantic_settings import BaseSettings, SettingsConfigDict

_ENV_FILE = Path(__file__).resolve().parent.parent.parent / ".env"


class Settings(BaseSettings):
    # Core service URLs
    DATABASE_URL: str = Field(
        default="postgresql+psycopg2://user:pass@localhost:5432/db"
    )
    REDIS_URL: RedisDsn = Field(default="redis://localhost:6379/0")
    SENTRY_DSN: Optional[HttpUrl] = Field(default=None)
    FRONTEND_ORIGIN: HttpUrl = Field(default="http://localhost:5173")

    @field_validator("SENTRY_DSN", mode="before")
    @classmethod
    def _empty_str_to_none(cls, value: object) -> object:
        """Treat empty or whitespace-only SENTRY_DSN strings as unset."""
        if isinstance(value, str) and not value.strip():
            return None
        return value
    ENVIRONMENT: str = Field(default="development")
    DEBUG: bool = Field(default=False)
    CORS_ORIGINS: Optional[str] = Field(default=None)
    RATE_LIMIT_ENABLED: bool = Field(default=True)

    # LLM configuration (preserve existing env vars)
    LLM_PRIMARY: str = Field(default="gemini")
    LLM_FALLBACK: str = Field(default="groq")
    LLM_CACHE: str = Field(default="0")
    GEMINI_API_KEY: Optional[SecretStr] = Field(default=None)
    GROQ_API_KEY: Optional[SecretStr] = Field(default=None)
    GEMINI_TEXT_MODEL: Optional[str] = Field(default=None)
    GROQ_MODEL: Optional[str] = Field(default=None)
    GEMINI_FAST_MODEL: Optional[str] = Field(default=None)
    GROQ_FAST_MODEL: Optional[str] = Field(default=None)
    LLM_TIMEOUT_SECONDS: float = Field(default=25.0, ge=2.0, le=120.0)
    LLM_MAX_CONCURRENCY: int = Field(default=2, ge=1, le=32)
    LLM_PROVIDER_MAX_CONCURRENCY: int = Field(default=1, ge=1, le=16)
    LLM_MIN_REQUEST_INTERVAL_SECONDS: float = Field(default=0.35, ge=0.0, le=10.0)
    LLM_GROQ_TPM_LIMIT: int = Field(default=7200, ge=500, le=1000000)
    LLM_MAX_RETRIES: int = Field(default=2, ge=1, le=5)
    LLM_MAX_OUTPUT_TOKENS: int = Field(default=2048, ge=256, le=8192)
    COPILOT_STREAM_TIMEOUT_SECONDS: float = Field(default=30.0, ge=2.0, le=120.0)
    PIPELINE_AGENT_TIMEOUT_SECONDS: float = Field(default=45.0, ge=5.0, le=300.0)
    # Local Vision AI (Ollama + Qwen3-VL) configuration
    OLLAMA_BASE_URL: str = Field(default="http://127.0.0.1:11434")
    OLLAMA_VISION_MODEL: str = Field(default="qwen3-vl:2b")
    OLLAMA_TIMEOUT_SECONDS: float = Field(default=120.0, ge=10.0, le=600.0)
    LOCAL_VISION_ENABLED: bool = Field(default=True)
    LOCAL_VISION_VIEW_MAX_DIM: int = Field(default=672, ge=256, le=2048)
    LOCAL_VISION_MAX_VIEWS_PER_IMAGE: int = Field(default=18, ge=1, le=36)
    LOCAL_VISION_MAX_RETRIES: int = Field(default=1, ge=0, le=3)
    LOCAL_VISION_CACHE_ENABLED: bool = Field(default=True)
    LOCAL_VISION_CACHE_DIR: str = Field(default="storage/vision_cache")
    VISION_PROVIDER_PRIORITY: list[str] = Field(default_factory=lambda: ["ollama", "gemini", "groq"])
    TAVILY_API_KEY: Optional[SecretStr] = Field(default=None)
    ENABLE_COPILOT_EXTERNAL_RESEARCH: bool = Field(default=True)
    EXTERNAL_RESEARCH_TIMEOUT_SECONDS: float = Field(default=12.0, ge=2.0, le=60.0)
    EXTERNAL_FRESHNESS_MAX_AGE_DAYS: int = Field(default=730, ge=30, le=3650)
    EXTERNAL_REGULATORY_MAX_AGE_DAYS: int = Field(default=1825, ge=365, le=7300)

    @field_validator(
        "GEMINI_TEXT_MODEL",
        "GROQ_MODEL",
        "GEMINI_FAST_MODEL",
        "GROQ_FAST_MODEL",
        "TAVILY_API_KEY",
        mode="before",
    )
    @classmethod
    def _empty_optional_to_none(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    # Phase 3 Knowledge Ingestion & Embedding configuration
    KNOWLEDGE_STORAGE_DIR: str = Field(default="storage/knowledge")
    PRODUCT_STORAGE_DIR: str = Field(default="storage/products")
    MAX_UPLOAD_SIZE_BYTES: int = Field(default=10 * 1024 * 1024, ge=1)
    CHUNK_SIZE_CHARS: int = Field(default=1000, ge=100)
    CHUNK_OVERLAP_CHARS: int = Field(default=200, ge=0)
    EMBEDDING_PROVIDER: str = Field(default="none")
    EMBEDDING_MODEL: str = Field(default="unconfigured")
    EMBEDDING_DIMENSION: int = Field(default=64, ge=1)

    # Phase 3 Checkpoint 3 Retrieval & RAG configuration
    RETRIEVAL_MAX_QUERY_LENGTH: int = Field(default=1000, ge=10)
    RETRIEVAL_DEFAULT_LIMIT: int = Field(default=10, ge=1)
    RETRIEVAL_MAX_LIMIT: int = Field(default=50, ge=1)
    RETRIEVAL_MIN_SCORE: float = Field(default=0.05, ge=0.0, le=1.0)
    RAG_MAX_CONTEXT_CHUNKS: int = Field(default=6, ge=1)
    RAG_MAX_CONTEXT_CHARS: int = Field(default=8000, ge=500)

    # Phase 4+ Geography configuration (MVP default + expanded supported Indian states)
    ENABLE_NOMINATIM_REVERSE_GEOCODING: bool = Field(default=True)
    NOMINATIM_BASE_URL: str = Field(default="https://nominatim.openstreetmap.org")
    NOMINATIM_USER_AGENT: str = Field(
        default="ProdaptMarketExpansion/1.0 (+https://openstreetmap.org)"
    )
    MVP_APPROVED_STATES: list[str] = Field(default_factory=lambda: ["Karnataka", "Kerala", "Telangana"])
    SUPPORTED_EXPANSION_STATES: list[str] = Field(
        default_factory=lambda: [
            "Karnataka",
            "Kerala",
            "Telangana",
            "Maharashtra",
            "Tamil Nadu",
            "Delhi",
            "Gujarat",
            "West Bengal",
            "Uttar Pradesh",
            "Rajasthan",
            "Punjab",
            "Himachal Pradesh",
            "Haryana",
            "Madhya Pradesh",
            "Andhra Pradesh",
            "Odisha",
            "Assam",
            "Goa",
        ]
    )

    # Phase 9 Orchestration & Celery/Redis configuration
    CELERY_BROKER_URL: Optional[str] = Field(default=None)
    CELERY_RESULT_BACKEND: Optional[str] = Field(default=None)
    CELERY_TASK_SOFT_TIME_LIMIT: int = Field(default=300, ge=10)
    CELERY_TASK_TIME_LIMIT: int = Field(default=360, ge=15)
    CELERY_WORKER_CONCURRENCY: int = Field(default=2, ge=1)
    PIPELINE_MAX_RETRIES: int = Field(default=3, ge=0, le=10)
    PIPELINE_RETRY_BACKOFF_BASE_SECONDS: float = Field(default=2.0, ge=0.1)
    PIPELINE_RETRY_BACKOFF_MAX_SECONDS: float = Field(default=60.0, ge=1.0)
    PIPELINE_ENABLE_JITTER: bool = Field(default=True)
    ALLOW_SYNC_PIPELINE_FALLBACK: bool = Field(default=True)

    # Phase 11 Playbook & PDF export configuration
    PLAYBOOK_STORAGE_DIR: str = Field(default="storage/playbooks")

    # Phase 12 AI Copilot configuration
    COPILOT_MAX_MESSAGE_CHARS: int = Field(default=4000, ge=100, le=20000)
    COPILOT_HISTORY_LIMIT: int = Field(default=12, ge=2, le=50)
    COPILOT_CONTEXT_MAX_CHARS: int = Field(default=14000, ge=2000, le=50000)

    # Authentication & Account configuration
    AUTH_SECRET_KEY: Optional[SecretStr] = Field(default=None)
    ACCESS_TOKEN_EXPIRE_MINUTES: int = Field(default=60, ge=5, le=1440)
    REFRESH_TOKEN_EXPIRE_DAYS: int = Field(default=14, ge=1, le=90)
    PASSWORD_RESET_EXPIRE_MINUTES: int = Field(default=30, ge=5, le=180)
    AUTH_COOKIE_NAME: str = Field(default="prodapt_access")
    AUTH_REFRESH_COOKIE_NAME: str = Field(default="prodapt_refresh")
    AUTH_COOKIE_SECURE: Optional[bool] = Field(default=None)
    SMTP_HOST: Optional[str] = Field(default=None)
    SMTP_PORT: int = Field(default=587, ge=1, le=65535)
    SMTP_FROM_EMAIL: Optional[str] = Field(default=None)

    @field_validator("AUTH_SECRET_KEY", "SMTP_HOST", "SMTP_FROM_EMAIL", mode="before")
    @classmethod
    def _empty_auth_optional_to_none(cls, value: object) -> object:
        if isinstance(value, str) and not value.strip():
            return None
        return value

    model_config = SettingsConfigDict(
        env_file=str(_ENV_FILE),
        env_file_encoding="utf-8",
        case_sensitive=False,
        extra="ignore",
    )


# Instantiate a singleton Settings object for import elsewhere
settings = Settings()

_DEFAULT_DEV_DB_URL = "postgresql+psycopg2://user:pass@localhost:5432/db"


def validate_production_configuration(
    cfg: Settings,
    cors_origins: Optional[list[str]] = None,
) -> list[str]:
    """Validate mandatory production settings; raise RuntimeError on insecure configuration.

    Returns non-fatal operational warnings (without ever returning secret values).
    """
    warnings: list[str] = []
    if cfg.ENVIRONMENT.strip().lower() != "production":
        return warnings

    errors: list[str] = []

    secret_val = cfg.AUTH_SECRET_KEY.get_secret_value().strip() if cfg.AUTH_SECRET_KEY else ""
    if not secret_val or secret_val.upper().startswith("CHANGE_ME") or len(secret_val) < 32:
        errors.append("AUTH_SECRET_KEY must be set to a random secret (>= 32 chars) in production.")

    db_url = str(cfg.DATABASE_URL or "").strip()
    if not db_url or db_url == _DEFAULT_DEV_DB_URL or "CHANGE_ME" in db_url:
        errors.append("DATABASE_URL must be configured with real database credentials in production.")

    if cors_origins is None:
        raw_origins = cfg.CORS_ORIGINS or str(cfg.FRONTEND_ORIGIN)
        cors_origins = [item.strip().rstrip("/") for item in raw_origins.split(",") if item.strip()]
    if any(origin == "*" for origin in cors_origins):
        errors.append("CORS_ORIGINS cannot contain wildcard '*' when credentialed cookies are enabled in production.")

    if errors:
        raise RuntimeError("Invalid production configuration: " + " ".join(errors))

    if cfg.AUTH_COOKIE_SECURE is False:
        warnings.append("AUTH_COOKIE_SECURE is explicitly false in production; set true behind HTTPS.")
    if not cfg.SMTP_HOST:
        warnings.append("SMTP_HOST is not configured; password reset emails will not be delivered externally.")
    if not cfg.SENTRY_DSN:
        warnings.append("SENTRY_DSN is not configured; Sentry error reporting is disabled.")

    return warnings

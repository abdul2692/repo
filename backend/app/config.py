import os
from functools import lru_cache
from typing import List

from pydantic import field_validator, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )

    app_name: str = "RepoLearn API"
    environment: str = "development"
    database_url: str = ""
    cors_origins: str = "http://localhost:5173,http://127.0.0.1:5173"

    jwt_secret: str = "change-me-in-production-use-a-long-random-secret"
    jwt_algorithm: str = "HS256"
    jwt_expire_minutes: int = 60 * 24 * 7

    anthropic_api_key: str = ""
    anthropic_model_primary: str = "claude-sonnet-4-20250514"
    anthropic_model_validator: str = "claude-3-5-haiku-latest"

    gemini_api_key: str = ""
    gemini_model_primary: str = "gemini-2.5-flash"
    gemini_model_validator: str = "gemini-2.5-flash"
    ai_provider: str = "auto"

    runner: str = "subprocess"
    runner_timeout_seconds: int = 10
    runner_docker_image: str = "repolearn-sandbox:latest"

    razorpay_key_id: str = ""
    razorpay_key_secret: str = ""
    razorpay_plan_id: str = ""
    razorpay_plan_id_yearly: str = ""
    razorpay_webhook_secret: str = ""
    allow_mock_billing: bool = False

    free_repos_per_month: int = 2
    pro_repos_per_month: int = 30
    free_questions_per_repo: int = 5
    free_sandbox_runs_per_day: int = 20
    free_debug_runs_per_day: int = 3

    pro_monthly_amount_paise: int = 14900
    pro_yearly_amount_paise: int = 99900

    max_repo_size_bytes: int = 50 * 1024 * 1024
    max_repo_files: int = 300
    max_single_file_bytes: int = 200 * 1024

    login_rate_limit_attempts: int = 5
    login_rate_limit_window_seconds: int = 300

    @model_validator(mode="after")
    def resolve_runtime_defaults(self) -> "Settings":
        if not self.database_url:
            env_pg, _source = self._find_postgres_env()
            if env_pg:
                self.database_url = env_pg
            elif os.environ.get("VERCEL"):
                self.database_url = "sqlite:////tmp/repolearn.db"
            else:
                self.database_url = "sqlite:///./repolearn.db"
        if not self.gemini_api_key:
            google_key = (
                os.environ.get("GOOGLE_API_KEY", "").strip()
                or os.environ.get("gemini", "").strip()
            )
            if google_key:
                self.gemini_api_key = google_key
        return self

    @staticmethod
    def _find_postgres_env() -> tuple[str, str]:
        preferred_keys = (
            "DATABASE_URL",
            "POSTGRES_URL",
            "POSTGRES_PRISMA_URL",
            "POSTGRES_URL_NON_POOLING",
            "DATABASE_URL_UNPOOLED",
        )
        for key in preferred_keys:
            val = os.environ.get(key, "").strip()
            if val:
                return val, key

        # Support Vercel Marketplace/Neon custom prefixes (e.g. NEON_DATABASE_URL).
        prefixed = sorted(
            k
            for k in os.environ
            if (k.endswith("_DATABASE_URL") or k.endswith("_POSTGRES_URL"))
            and os.environ.get(k, "").strip()
        )
        for key in prefixed:
            return os.environ[key].strip(), key

        if os.environ.get("VERCEL"):
            return "", "vercel_tmp_sqlite_fallback"
        return "", "local_sqlite_fallback"

    @property
    def database_backend(self) -> str:
        url = self.database_url.strip().strip('"').strip("'").lower()
        return "postgres" if url.startswith(("postgres://", "postgresql://", "postgresql+")) else "sqlite"

    @property
    def database_env_source(self) -> str:
        _val, source = self._find_postgres_env()
        if source.endswith("_fallback") and self.database_url and not self.database_url.startswith("sqlite"):
            return "DATABASE_URL"
        return source

    @field_validator("runner")
    @classmethod
    def validate_runner(cls, v: str) -> str:
        normalized = v.strip().lower()
        if normalized not in {"subprocess", "docker"}:
            raise ValueError("RUNNER must be 'subprocess' or 'docker'")
        return normalized

    @property
    def cors_origin_list(self) -> List[str]:
        origins = [o.strip() for o in self.cors_origins.split(",") if o.strip()]
        vercel_url = os.environ.get("VERCEL_URL", "").strip()
        if vercel_url:
            origin = f"https://{vercel_url}"
            if origin not in origins:
                origins.append(origin)
        return origins

    @property
    def has_anthropic_key(self) -> bool:
        return bool(self.anthropic_api_key and self.anthropic_api_key.strip())

    @property
    def has_gemini_key(self) -> bool:
        return bool(self.gemini_api_key and self.gemini_api_key.strip())

    @property
    def has_ai_key(self) -> bool:
        return self.has_gemini_key or self.has_anthropic_key

    @property
    def active_ai_provider(self) -> str:
        pref = self.ai_provider.strip().lower()
        if pref == "gemini" and self.has_gemini_key:
            return "gemini"
        if pref == "anthropic" and self.has_anthropic_key:
            return "anthropic"
        if self.has_gemini_key:
            return "gemini"
        if self.has_anthropic_key:
            return "anthropic"
        return "none"

    @property
    def has_razorpay_keys(self) -> bool:
        return bool(
            self.razorpay_key_id.strip()
            and self.razorpay_key_secret.strip()
        )

    @property
    def is_production(self) -> bool:
        return self.environment.strip().lower() == "production" or bool(os.environ.get("VERCEL"))

    @property
    def mock_billing_enabled(self) -> bool:
        return bool(self.allow_mock_billing and not self.has_razorpay_keys and not self.is_production)


@lru_cache
def get_settings() -> Settings:
    return Settings()

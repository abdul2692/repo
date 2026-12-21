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

    runner: str = "subprocess"
    runner_timeout_seconds: int = 10
    runner_docker_image: str = "repolearn-sandbox:latest"

    razorpay_key_id: str = ""
    razorpay_key_secret: str = ""
    razorpay_plan_id: str = ""
    razorpay_webhook_secret: str = ""

    free_repos_per_month: int = 2
    pro_repos_per_month: int = 20
    free_sandbox_runs_per_day: int = 20

    max_repo_size_bytes: int = 50 * 1024 * 1024
    max_repo_files: int = 300
    max_single_file_bytes: int = 200 * 1024

    login_rate_limit_attempts: int = 5
    login_rate_limit_window_seconds: int = 300

    @model_validator(mode="after")
    def resolve_runtime_defaults(self) -> "Settings":
        if not self.database_url:
            env_pg = (
                os.environ.get("DATABASE_URL")
                or os.environ.get("POSTGRES_URL")
                or os.environ.get("POSTGRES_URL_NON_POOLING")
            )
            if env_pg:
                self.database_url = env_pg
            elif os.environ.get("VERCEL"):
                self.database_url = "sqlite:////tmp/repolearn.db"
            else:
                self.database_url = "sqlite:///./repolearn.db"
        return self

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
    def has_razorpay_keys(self) -> bool:
        return bool(
            self.razorpay_key_id.strip()
            and self.razorpay_key_secret.strip()
            and self.razorpay_plan_id.strip()
        )


@lru_cache
def get_settings() -> Settings:
    return Settings()

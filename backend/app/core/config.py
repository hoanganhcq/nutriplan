import re
from functools import lru_cache
from typing import Literal
from urllib.parse import urlsplit

from pydantic import AliasChoices, Field, SecretStr, model_validator
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Meal Analysis API"
    app_version: str = "0.1.0"

    environment: Literal["development", "dev", "test", "demo", "production"] = Field(
        default="development",
        validation_alias=AliasChoices("ENVIRONMENT", "ENV", "environment"),
    )

    database_url: str
    auth_token_ttl_seconds: int = Field(default=86400, ge=60)
    auth_max_failures: int = Field(default=5, ge=1)
    auth_lock_seconds: int = Field(default=900, ge=1)
    auth_policy_version: str = "0.1"
    database_connect_timeout_seconds: int = Field(default=5, ge=1, le=30)
    database_ssl_ca: str | None = None
    vision_provider: Literal["unavailable", "http", "vietfood", "mock"] = "unavailable"
    vision_url: str | None = None
    vision_http_contract: Literal["detections", "vietfood-v1"] = "detections"
    vision_http_fallback_local: bool = False
    vision_api_key: str | None = None
    vision_mock_detections: str = "[]"
    vision_health_url: str | None = None
    vision_health_timeout_seconds: float = Field(default=1.0, gt=0, le=5)
    medical_llm_url: str | None = None
    medical_llm_model: str | None = None
    medical_llm_api_key: SecretStr | None = None
    llm_provider: str | None = None
    llm_provider_order: str | None = None
    groq_api_key: SecretStr | None = None
    groq_model: str = "auto"
    groq_base_url: str = "https://api.groq.com/openai/v1"
    llm_timeout_s: float = Field(default=8, ge=1, le=20)
    llm_max_retries: int = Field(default=1, ge=0, le=2)
    llm_fallback_local: bool = True
    explain_always_call_llm: bool = True
    explain_fallback_template: bool = True
    continuous_learning_enabled: bool = False
    continuous_learning_dir: str = "data/continuous_learning/vision_dataset"
    local_medical_llm_api_key: SecretStr | None = None
    local_llm_host: str = "127.0.0.1"
    local_llm_port: int = Field(default=8081, ge=1, le=65535)
    local_llm_model: str = "nutriplan-local"
    tryflama_demo_url: str | None = None
    tryflama_demo_model: str | None = None
    tryflama_demo_api_key: SecretStr | None = None
    openai_base_url: str | None = None
    openai_model: str | None = None
    openai_api_key: SecretStr | None = None
    openai_api_key_backup: SecretStr | None = None
    openai_api_keys: SecretStr | None = None
    vision_timeout_seconds: float = Field(default=30, gt=0, le=60)
    vision_feedback_enabled: bool = False
    max_request_bytes: int = Field(
        default=42 * 1024 * 1024, ge=1024, le=64 * 1024 * 1024
    )

    cors_origins: list[str] = Field(default_factory=list)
    staging_access_enabled: bool = False
    staging_access_token: SecretStr | None = None
    testing_console_enabled: bool = False
    testing_console_auth_required: bool = True
    testing_console_token: SecretStr | None = None
    testing_console_dir: str = "tests/reports/testing-console"

    @model_validator(mode="after")
    def validate_production(self):
        if self.llm_provider_order:
            order = [part.strip() for part in self.llm_provider_order.split(",")]
            if set(order) - {"groq", "gemini", "local"} or len(order) != len(
                set(order)
            ):
                raise ValueError(
                    "LLM_PROVIDER_ORDER requires unique values: groq, gemini, local"
                )
        if self.testing_console_enabled:
            if (
                self.environment == "production"
                and not self.testing_console_auth_required
            ):
                raise ValueError(
                    "TESTING_CONSOLE_AUTH_REQUIRED must be true in production"
                )
            if self.testing_console_auth_required and (
                self.testing_console_token is None
                or not re.fullmatch(
                    r"[A-Za-z0-9_-]{43,256}",
                    self.testing_console_token.get_secret_value(),
                )
            ):
                raise ValueError(
                    "Testing console requires a 43-256 character URL-safe token"
                )
        if self.local_llm_host not in {"127.0.0.1", "localhost", "::1"}:
            raise ValueError(
                "Local LLM host must be loopback; use HTTPS provider for remote LLM"
            )
        token = self.staging_access_token
        if self.staging_access_enabled:
            if token is None or not re.fullmatch(
                r"[A-Za-z0-9_-]{43,256}", token.get_secret_value()
            ):
                raise ValueError(
                    "Enabled staging access requires a 43-256 character URL-safe token"
                )
        elif token is not None:
            raise ValueError("Set STAGING_ACCESS_ENABLED when providing its token")
        for origin in self.cors_origins:
            parsed = urlsplit(origin)
            if (
                parsed.scheme not in {"http", "https"}
                or not parsed.hostname
                or parsed.username
                or parsed.password
                or parsed.path
                or parsed.query
                or parsed.fragment
                or "*" in origin
            ):
                raise ValueError(
                    "CORS_ORIGINS must contain exact origins without paths"
                )
        if self.vision_provider == "http" and not (
            self.vision_url and self.vision_health_url
        ):
            raise ValueError("HTTP vision requires VISION_URL and VISION_HEALTH_URL")
        if self.environment == "production":
            if not self.cors_origins or any(
                urlsplit(origin).scheme != "https"
                or urlsplit(origin).hostname in {"localhost", "127.0.0.1", "::1"}
                for origin in self.cors_origins
            ):
                raise ValueError("Production requires explicit HTTPS CORS_ORIGINS")
            if self.vision_provider == "mock":
                raise ValueError("Mock vision is forbidden in production")
        return self

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
        hide_input_in_errors=True,
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()

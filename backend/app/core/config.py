from functools import lru_cache

from pydantic import AliasChoices, Field, SecretStr
from pydantic_settings import BaseSettings, SettingsConfigDict


class Settings(BaseSettings):
    app_name: str = "Meal Analysis API"
    app_version: str = "0.1.0"

    environment: str = Field(
        default="development",
        validation_alias=AliasChoices("ENVIRONMENT", "ENV", "environment"),
    )

    database_url: str
    vision_provider: str = "unavailable"
    vision_url: str | None = None
    vision_api_key: str | None = None
    vision_mock_detections: str = "[]"
    vision_health_url: str | None = None
    vision_health_timeout_seconds: float = Field(default=1.0, gt=0, le=5)
    medical_llm_url: str | None = None
    medical_llm_model: str | None = None
    medical_llm_api_key: SecretStr | None = None
    llm_provider: str | None = None
    local_medical_llm_api_key: SecretStr | None = None
    tryflama_demo_api_key: SecretStr | None = None
    openai_base_url: str | None = None
    openai_model: str | None = None
    openai_api_key: SecretStr | None = None
    openai_api_key_backup: SecretStr | None = None
    openai_api_keys: SecretStr | None = None

    cors_origins: list[str] = [
        "http://localhost:5173",
        "http://127.0.0.1:5173",
    ]

    model_config = SettingsConfigDict(
        env_file=".env",
        env_file_encoding="utf-8",
        extra="ignore",
    )


@lru_cache
def get_settings() -> Settings:
    return Settings()


settings = get_settings()

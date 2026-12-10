import pytest
from pydantic import ValidationError

from app.core.config import Settings


def configured(**kwargs):
    return Settings(
        _env_file=None, database_url="mysql://test:test@localhost/nutriplan", **kwargs
    )


@pytest.mark.parametrize(
    "origins", [[], ["*"], ["http://localhost:5173"], ["https://app.example.com/"]]
)
def test_production_rejects_unsafe_cors(origins):
    with pytest.raises(ValidationError):
        configured(environment="production", cors_origins=origins)


def test_production_manual_mode_requires_no_ai_or_storage_secrets(monkeypatch):
    monkeypatch.delenv("VISION_PROVIDER", raising=False)
    monkeypatch.delenv("VISION_API_KEY", raising=False)
    config = configured(
        environment="production", cors_origins=["https://app.example.com"]
    )
    assert config.vision_provider == "unavailable"
    assert config.vision_api_key is None


def test_production_forbids_fake_ai():
    with pytest.raises(ValidationError):
        configured(
            environment="production",
            cors_origins=["https://app.example.com"],
            vision_provider="mock",
        )


def test_http_inference_requires_inference_and_health_urls():
    with pytest.raises(ValidationError):
        configured(vision_provider="http", vision_url="https://ai.example.com/analyze")

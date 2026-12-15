import time
from concurrent.futures import ThreadPoolExecutor
from unittest.mock import Mock

import pytest

from app.core.config import settings
from app.services import health_service


@pytest.fixture(autouse=True)
def isolated_cache(monkeypatch):
    monkeypatch.setattr(settings, "vision_provider", "http")
    monkeypatch.setattr(settings, "vision_url", "https://isolated.invalid/predict")
    monkeypatch.setattr(settings, "vision_health_url", "https://isolated.invalid/ready")
    monkeypatch.setattr(health_service, "_vision_readiness_cache", None)


@pytest.mark.parametrize("status", ["ok", "down"])
def test_cache_reuses_probe_until_ttl_and_recovers(monkeypatch, status):
    clock = [1000.0]
    monkeypatch.setattr(health_service.time, "monotonic", lambda: clock[0])
    probe = Mock(return_value=status)
    monkeypatch.setattr(health_service, "vision_status", probe)
    for _ in range(100):
        assert health_service.cached_vision_status() == status
    probe.assert_called_once()
    probe.return_value = "ok" if status == "down" else "down"
    clock[0] += 300
    assert health_service.cached_vision_status() == probe.return_value
    assert probe.call_count == 2


def test_parallel_tabs_and_health_calls_coalesce(monkeypatch):
    def slow():
        time.sleep(0.02)
        return "ok"

    probe = Mock(side_effect=slow)
    monkeypatch.setattr(health_service, "vision_status", probe)
    with ThreadPoolExecutor(12) as pool:
        assert (
            list(pool.map(lambda _: health_service.cached_vision_status(), range(24)))
            == ["ok"] * 24
        )
    probe.assert_called_once()


def test_key_or_endpoint_change_invalidates_cache(monkeypatch):
    probe = Mock(return_value="ok")
    monkeypatch.setattr(health_service, "vision_status", probe)
    health_service.cached_vision_status()
    monkeypatch.setattr(
        settings, "vision_api_key", "synthetic-test-key-not-a-real-secret"
    )
    health_service.cached_vision_status()
    monkeypatch.setattr(settings, "vision_health_url", "https://other.invalid/ready")
    health_service.cached_vision_status()
    assert probe.call_count == 3


def test_non_http_status_is_never_cached(monkeypatch):
    monkeypatch.setattr(settings, "vision_provider", "vietfood")
    probe = Mock(side_effect=["down", "ok"])
    monkeypatch.setattr(health_service, "vision_status", probe)
    assert health_service.cached_vision_status() == "down"
    assert health_service.cached_vision_status() == "ok"

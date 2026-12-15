import json
from hashlib import sha256
from types import SimpleNamespace
from unittest.mock import Mock

from app.core.config import settings
from app.services import health_service, meal_service, vietfood


def test_local_health_requires_successful_model_initialization(monkeypatch):
    monkeypatch.setattr(settings, "vision_provider", "vietfood")
    monkeypatch.setattr(vietfood, "_ready", False)
    monkeypatch.setattr(vietfood, "_assets_present", lambda: True)
    monkeypatch.setattr(vietfood, "_catalog", lambda: None)
    predict = Mock(side_effect=RuntimeError("invalid checkpoint"))
    monkeypatch.setattr(vietfood, "_model", lambda: SimpleNamespace(predict=predict))
    assert not vietfood.initialize()
    assert health_service.vision_status() == "degraded"
    predict.side_effect = None
    assert vietfood.initialize()
    assert health_service.vision_status() == "ok"
    assert predict.call_count == 2
    assert vietfood.initialize()
    assert predict.call_count == 2


def test_local_model_suggestions_are_not_added_as_confirmed_foods(monkeypatch):
    monkeypatch.setattr(settings, "vision_provider", "vietfood")
    monkeypatch.setattr(meal_service.consent_service, "get", lambda *args: {})
    suggestion = {"name": "Hamburger", "grams": 861, "dishes": []}
    monkeypatch.setattr(vietfood, "recognize", lambda *args: ([suggestion], []))
    create = Mock(return_value=42)
    monkeypatch.setattr(meal_service.meal_repository, "create", create)
    add_item = Mock()
    monkeypatch.setattr(meal_service.meal_repository, "add_item", add_item)
    persisted = {}
    monkeypatch.setattr(
        meal_service.meal_repository, "set_recognition",
        lambda db, meal_id, value: persisted.update(recognition=json.loads(value)),
    )
    monkeypatch.setattr(
        meal_service, "detail", lambda *args: {"items": [], **persisted}
    )
    result = meal_service.analyze(
        Mock(), 1, 1, [("image/png", b"image")], "lunch", None, [], False
    )
    assert result["recognition"] == [suggestion]
    assert result["items"] == []
    assert json.loads(create.call_args.kwargs["image_digests"]) == [
        sha256(b"image").hexdigest()
    ]
    add_item.assert_not_called()

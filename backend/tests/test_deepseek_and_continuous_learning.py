import io
import json

import pytest
from fastapi.testclient import TestClient
from PIL import Image
from pydantic import SecretStr

from app.core.config import settings
from app.main import app
from app.services import (
    local_explanation,
    meal_guidance,
    medical_llm,
    vietfood,
)


def _sample_jpeg() -> bytes:
    img = Image.new("RGB", (64, 64), color=(210, 160, 90))
    buf = io.BytesIO()
    img.save(buf, format="JPEG", quality=85)
    return buf.getvalue()


def test_primary_llm_falls_back_to_local_then_template(monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "openai_compatible")
    monkeypatch.setattr(
        settings,
        "openai_base_url",
        "https://generativelanguage.googleapis.com/v1beta/openai",
    )
    monkeypatch.setattr(settings, "openai_model", "gemini-2.5-flash-lite")
    monkeypatch.setattr(settings, "openai_api_key", SecretStr("test-primary-key"))
    monkeypatch.setattr(settings, "llm_fallback_local", True)

    remote_calls = []
    local_calls = []

    def remote_ok(messages, *, max_tokens=56):
        remote_calls.append(messages)
        content = json.dumps(
            {
                "explanation": (
                    "Bữa ăn cung cấp 500 kcal. Người trưởng thành tăng huyết áp nên "
                    "giữ tổng natri dưới 2.000 mg và hạn chế chấm nước mắm."
                ),
                "primaryAdviceId": "HTN_SODIUM",
                "citedIds": ["HTN_SODIUM"],
            },
            ensure_ascii=False,
        )
        return {"choices": [{"message": {"content": content}}]}

    monkeypatch.setattr(local_explanation, "_remote_call", remote_ok)
    monkeypatch.setattr(
        local_explanation,
        "request",
        lambda *a, **kw: local_calls.append(1) or pytest.fail("Should not call local"),
    )

    profile = {"age": 46, "health_conditions": ["hypertension"], "allergies": []}
    meal = {"knownTotals": {"kcal": 500.0}, "missingNutrients": [], "items": []}
    res = meal_guidance.explain(profile, meal, 80)
    assert res["generatedBy"] == "llm"
    assert len(remote_calls) == 1
    assert not local_calls

    monkeypatch.setattr(local_explanation, "_remote_call", lambda *a, **kw: None)

    def local_ok(path, *, payload=None, timeout):
        local_calls.append(path)
        content = json.dumps(
            {
                "explanation": (
                    "Bữa ăn có 500 kcal; hãy kiểm soát lượng muối và nước chấm "
                    "trong ngày dưới 2.000 mg natri."
                ),
                "primaryAdviceId": "HTN_SODIUM",
                "citedIds": ["HTN_SODIUM"],
            },
            ensure_ascii=False,
        )
        return {"choices": [{"message": {"content": content}}]}

    monkeypatch.setattr(local_explanation, "request", local_ok)
    res_local = meal_guidance.explain(profile, meal, 80)
    assert res_local["generatedBy"] == "llm"
    assert len(local_calls) == 1

    def local_down(*a, **kw):
        raise OSError("Local llama down")

    monkeypatch.setattr(local_explanation, "request", local_down)
    res_tpl = meal_guidance.explain(profile, meal, 80)
    assert res_tpl["generatedBy"] == "template"
    assert res_tpl["advice"][0]["adviceId"] == "HTN_SODIUM"


def test_medical_llm_falls_back_to_local_on_http_402(monkeypatch):
    from urllib.error import HTTPError

    monkeypatch.setattr(settings, "llm_provider", "openai_compatible")
    monkeypatch.setattr(
        settings,
        "openai_base_url",
        "https://generativelanguage.googleapis.com/v1beta/openai",
    )
    monkeypatch.setattr(settings, "openai_model", "gemini-2.5-flash-lite")
    monkeypatch.setattr(settings, "openai_api_key", SecretStr("test-key"))
    monkeypatch.setattr(settings, "llm_fallback_local", True)
    monkeypatch.setattr(
        settings, "local_medical_llm_api_key", SecretStr("local-secret")
    )

    class StubOpener:
        def open(self, req, timeout=8):
            if "generativelanguage.googleapis.com" in req.full_url:
                raise HTTPError(req.full_url, 402, "Payment Required", {}, None)
            assert req.full_url == medical_llm.local_url()
            assert req.get_header("Authorization") == "Bearer local-secret"
            picked = json.dumps({"R1": {"reason": 1, "action": 0}})
            self._body = json.dumps(
                {"choices": [{"message": {"content": picked}}]}
            ).encode()
            return self

        def read(self, limit):
            return self._body

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    monkeypatch.setattr(medical_llm, "build_opener", lambda *_: StubOpener())
    evidence = [{"id": "R1", "reasons": ["A", "B"], "actions": ["Do X"]}]
    assert medical_llm.explain(evidence) == {"R1": {"reason": "B", "action": "Do X"}}


def test_vision_service_exposes_supported_dishes_and_local_mode(monkeypatch):
    monkeypatch.setattr(settings, "vision_provider", "vietfood")
    monkeypatch.setattr(vietfood, "available", lambda: True)

    with TestClient(app) as client:
        resp = client.get("/services/vision")
    assert resp.status_code == 200
    body = resp.json()
    assert body["status"] == "available"
    assert body["provider"] == "vietfood"
    assert body["processing"] == "local"
    assert body["maxImages"] == 5
    assert "fallbackProvider" not in body
    assert len(body["supportedDishes"]) == 57
    assert "Phở" in body["supportedDishes"]
    assert "Súp cua" in body["supportedDishes"]


def test_vietfood_recognize_supports_multiple_images_and_image_index(monkeypatch):
    from unittest.mock import Mock

    monkeypatch.setattr(vietfood, "available", lambda: True)
    monkeypatch.setattr(vietfood, "_import_food", lambda db, food, sources: 101)
    monkeypatch.setattr(
        vietfood,
        "_model",
        lambda: type(
            "ModelStub",
            (),
            {
                "predict": staticmethod(
                    lambda raw: {
                        "schema_version": "1.0.0",
                        "image": {"width": 100, "height": 100},
                        "detections": [
                            {
                                "detection_id": "d0",
                                "dataset_class_id": 0,
                                "label": "Banh canh",
                                "confidence": 0.9,
                                "bbox_xyxy": [10.0, 20.0, 80.0, 90.0],
                                "portion": {"estimated_mass_g": 350.0},
                            }
                        ],
                        "warnings": [],
                    }
                )
            },
        )(),
    )
    suggestions, _ = vietfood.recognize(
        Mock(),
        [("image/jpeg", _sample_jpeg()), ("image/jpeg", _sample_jpeg())],
    )
    assert len(suggestions) == 2
    assert suggestions[0]["regions"][0]["imageIndex"] == 0
    assert suggestions[1]["regions"][0]["imageIndex"] == 1


@pytest.mark.integration
def test_vietfood_continuous_learning_dataset_export(monkeypatch, tmp_path):
    monkeypatch.setattr(settings, "vision_provider", "vietfood")
    monkeypatch.setattr(settings, "continuous_learning_dir", str(tmp_path))

    jpeg_bytes = _sample_jpeg()

    def fake_local_vietfood(db, images):
        _, _, foods, sources = vietfood._catalog()
        pho = foods["NIN_F_15065"]
        dish_id = vietfood._import_food(db, pho, sources)
        return (
            [
                {
                    "name": "Phở",
                    "confidence": 0.89,
                    "class_id": 0,
                    "grams": 380.0,
                    "estimatedCount": 1,
                    "regions": [{"imageIndex": 0, "bbox": [0.1, 0.2, 0.9, 0.8]}],
                    "dishes": [{"dishId": dish_id, "name": pho["name_vi"]}],
                }
            ],
            ["PORTION_UNVALIDATED"],
        )

    monkeypatch.setattr(vietfood, "recognize", fake_local_vietfood)

    with TestClient(app) as client:
        session = client.post("/sessions").json()
        headers = {"Authorization": f"Bearer {session['token']}"}
        hid = client.post(
            "/households", headers=headers, json={"name": "CL Household"}
        ).json()["household_id"]
        client.put(
            "/consents",
            headers=headers,
            json={
                "householdId": hid,
                "policyVersion": "0.1",
                "consents": {"store_health_profile": True},
            },
        )
        mid = client.post(
            "/members",
            headers=headers,
            json={"householdId": hid, "name": "Minh", "age": 34},
        ).json()["data"]["memberId"]

        analyzed = client.post(
            "/meals/analyze",
            headers=headers,
            data={"householdId": str(hid), "memberIds": f"[{mid}]"},
            files={"images": ("pho.jpg", jpeg_bytes, "image/jpeg")},
        )
        assert analyzed.status_code == 201, analyzed.text
        meal = analyzed.json()["data"]
        sug = meal["recognition"][0]
        assert sug["name"] == "Phở"
        dish_id = sug["dishes"][0]["dishId"]

        added = client.post(
            f"/meals/{meal['mealId']}/items",
            headers=headers,
            json={
                "dishId": dish_id,
                "grams": 450.0,
                "confirmWeight": True,
                "suggestionId": sug["suggestionId"],
            },
        )
        assert added.status_code == 201, added.text

        other_img = Image.new("RGB", (32, 32), color=(10, 20, 30))
        other_buf = io.BytesIO()
        other_img.save(other_buf, format="JPEG")
        bad_fb = client.post(
            f"/meals/{meal['mealId']}/vision-feedback/image",
            headers=headers,
            data={"verdict": "wrong_portion", "rating": "4", "imageIndex": "0"},
            files={"image": ("wrong.jpg", other_buf.getvalue(), "image/jpeg")},
        )
        assert bad_fb.status_code == 422
        assert bad_fb.json()["error"]["code"] == "MEAL_IMAGE_MISMATCH"

        saved_fb = client.post(
            f"/meals/{meal['mealId']}/vision-feedback/image",
            headers=headers,
            data={
                "verdict": "wrong_portion",
                "rating": "4",
                "comment": "Tô phở lớn khoảng 450g",
                "imageIndex": "0",
            },
            files={"image": ("pho.jpg", jpeg_bytes, "image/jpeg")},
        )
        assert saved_fb.status_code == 201, saved_fb.text
        fb_data = saved_fb.json()["data"]
        assert fb_data["providerUsed"] == "vietfood_local"
        assert fb_data["imageStored"] is True
        assert fb_data["yoloBoxesExported"] == 1
        assert fb_data["portionSamplesExported"] == 1
        assert fb_data["datasetSummary"]["totalEvaluations"] == 1
        assert fb_data["datasetSummary"]["portionMaeGrams"] == 70.0

        yolo_files = list((tmp_path / "labels").glob("*.txt"))
        img_files = list((tmp_path / "images").glob("*.jpg"))
        assert len(yolo_files) == 1 and len(img_files) == 1
        yolo_parts = yolo_files[0].read_text(encoding="utf-8").strip().split()
        assert len(yolo_parts) == 5
        assert float(yolo_parts[1]) == pytest.approx(0.5)
        assert float(yolo_parts[2]) == pytest.approx(0.5)
        assert float(yolo_parts[3]) == pytest.approx(0.8)
        assert float(yolo_parts[4]) == pytest.approx(0.6)

        portion_lines = (
            (tmp_path / "portion_regression.jsonl")
            .read_text(encoding="utf-8")
            .splitlines()
        )
        assert len(portion_lines) == 1
        portion_rec = json.loads(portion_lines[0])
        assert portion_rec["confirmedGrams"] == 450.0
        assert portion_rec["absGramError"] == 70.0

        listed = client.get(
            f"/meals/{meal['mealId']}/vision-feedback", headers=headers
        )
        assert listed.status_code == 200
        assert len(listed.json()["data"]["samples"]) == 1

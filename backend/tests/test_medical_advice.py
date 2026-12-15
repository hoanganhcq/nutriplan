import json
from urllib.error import HTTPError

import pytest
from fastapi.testclient import TestClient
from pydantic import SecretStr

from app.core.config import settings
from app.dependencies import get_db
from app.main import app
from app.services import medical_advice, medical_llm, nutrition_service
from app.services.vietfood import group_suggestions

HTN, DM, CKD = "hypertension", "diabetes", "kidney_disease"

# Each row creates a separate member and meal inside the local rollback fixture.
PROFILES = [
    ([], 35, "complete", "out_of_scope", None, []),
    ([HTN], 48, "complete", "ready", None, ["HTN_SODIUM"]),
    ([HTN], 62, "high", "ready", "caution", ["HTN_SODIUM"]),
    ([HTN], 45, "missing", "insufficient_data", None, ["HTN_SODIUM"]),
    ([DM], 53, "complete", "ready", None, ["DM_CARB"]),
    ([CKD], 67, "complete", "ready", None, ["CKD_K", "CKD_P"]),
    ([CKD], 61, "missing", "insufficient_data", None, ["CKD_P", "CKD_K"]),
    ([HTN, CKD], 69, "high", "ready", None, ["HTN_SODIUM", "CKD_K", "CKD_P"]),
    (
        [HTN, DM, CKD],
        71,
        "complete",
        "ready",
        None,
        ["HTN_SODIUM", "DM_CARB", "CKD_K", "CKD_P"],
    ),
    ([DM], 16, "complete", "out_of_scope", None, []),
]


def test_group_recognized_portions_without_inventing_missing_grams():
    candidates = [
        {
            "model_label": "lime",
            "detection_id": 1,
            "suggested_mass_g": 15.45,
            "candidate_food_ids": ["a"],
        },
        {
            "model_label": "lime",
            "detection_id": 2,
            "suggested_mass_g": 27.1,
            "candidate_food_ids": ["a"],
        },
        {
            "model_label": "lime",
            "detection_id": 3,
            "suggested_mass_g": None,
            "candidate_food_ids": ["a"],
        },
        {
            "model_label": "soup",
            "detection_id": 4,
            "suggested_mass_g": None,
            "candidate_food_ids": [],
        },
    ]
    result = group_suggestions(
        candidates,
        {1: 0.7, 2: 0.8, 3: 0.7, 4: 0.9},
        {"lime": "Chanh", "soup": "Canh"},
        {"a": {"name_vi": "Chanh, tươi"}},
        {"a": 23},
    )
    assert result[0]["grams"] == 42.55
    assert result[0]["detectionCount"] == 3 and result[0]["estimatedCount"] == 2
    assert result[0]["dishes"] == [{"dishId": 23, "name": "Chanh, tươi"}]
    assert result[1]["grams"] is None


def test_nutrition_estimates_show_in_advice_without_triggering_threshold():
    pho = {"vietfood_food_id": "NIN_F_15065", "confirmed_weight_g": 1000}
    metrics = nutrition_service.calculate([pho], include_estimates=True)
    sodium = next(row for row in metrics if row["key"] == "sodiumMg")
    assert sodium["value"] > 2000
    assert sodium["estimatedItems"] == 1 and sodium["knownItems"] == 0
    assert sodium["estimates"][0]["sampleCount"] >= 1
    assert sodium["estimates"][0]["method"] == "dish_energy_ratio_mean"
    added_sugar = next(row for row in metrics if row["key"] == "addedSugarG")
    assert added_sugar["value"] is None

    mixed = nutrition_service.calculate(
        [pho, {"confirmed_weight_g": 50}], include_estimates=True
    )
    sodium_partial = next(row for row in mixed if row["key"] == "sodiumMg")
    assert sodium_partial["value"] is None
    assert sodium_partial["availableSubtotal"] == sodium["value"]
    advice = medical_advice.evaluate({"age": 45, "health_conditions": [HTN]}, [pho])
    entry = advice["advice"][0]
    assert advice["status"] == "ready"
    assert entry["kind"] == "education"
    assert entry["level"] is None
    assert "limit" not in entry["comparison"]
    assert entry["facts"][0]["value"] == round(sodium["value"], 2)
    assert entry["facts"][0]["estimates"][0]["sourceUrl"].startswith(
        "https://viendinhduong.vn/"
    )
    partial = medical_advice.evaluate(
        {"age": 45, "health_conditions": [HTN]},
        [pho, {"confirmed_weight_g": 50}],
    )["advice"][0]["facts"][0]
    assert partial["value"] is None and partial["availableSubtotal"] == sodium["value"]
    empty = medical_advice.evaluate(
        {"age": 45, "health_conditions": [HTN]}, [{"confirmed_weight_g": 50}]
    )["advice"][0]["facts"][0]
    assert empty["value"] is None and empty["availableSubtotal"] is None
    zero = medical_advice.evaluate(
        {"age": 45, "health_conditions": [HTN]},
        [{
            "confirmed_weight_g": 50,
            "source_name": "Synthetic test",
            "source_url": "https://example.test",
            "sodium_mg_per_100g": 0,
        }],
    )["advice"][0]["facts"][0]
    assert zero["value"] == 0 and zero["knownItems"] == 1


def test_openai_compatible_tries_backup_after_invalid_key(monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "openai_compatible")
    monkeypatch.setattr(settings, "openai_base_url", "https://gateway.example.test/v1/")
    monkeypatch.setattr(settings, "openai_model", "test-model")
    monkeypatch.setattr(settings, "openai_api_key", SecretStr("synthetic-primary"))
    monkeypatch.setattr(
        settings, "openai_api_key_backup", SecretStr("synthetic-backup")
    )
    monkeypatch.setattr(
        settings, "openai_api_keys", SecretStr("synthetic-primary,synthetic-backup")
    )
    calls = []

    class StubModel:
        def open(self, request, timeout):
            assert request.full_url == "https://gateway.example.test/v1/chat/completions"
            assert json.loads(request.data)["model"] == "test-model"
            calls.append(request.get_header("Authorization"))
            if len(calls) == 1:
                raise HTTPError(request.full_url, 401, "Unauthorized", {}, None)
            return self

        def read(self, limit):
            answer = {
                "explanations": [{"id": "RULE", "reason": "Reason", "action": "Action"}]
            }
            return json.dumps(
                {"choices": [{"message": {"content": json.dumps(answer)}}]}
            ).encode()

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    monkeypatch.setattr(medical_llm, "build_opener", lambda *_: StubModel())
    evidence = [{"id": "RULE", "reasons": ["Reason"], "actions": ["Action"]}]
    assert medical_llm.explain(evidence) == {
        "RULE": {"reason": "Reason", "action": "Action"}
    }
    assert calls == ["Bearer synthetic-primary", "Bearer synthetic-backup"]


def test_tryflama_demo_uses_separate_key_and_sends_only_kb_wording(monkeypatch):
    monkeypatch.setattr(settings, "tryflama_demo_url", "https://demo.example.com/v1/chat/completions")
    monkeypatch.setattr(settings, "tryflama_demo_model", "demo-model")
    monkeypatch.setattr(settings, "llm_provider", "tryflama_demo")
    monkeypatch.setattr(settings, "openai_api_key", SecretStr("unused-test-key"))
    monkeypatch.setattr(settings, "tryflama_demo_api_key", None)
    assert not medical_llm.configured()
    monkeypatch.setattr(
        settings, "tryflama_demo_api_key", SecretStr("synthetic-demo-key")
    )
    assert medical_llm.configured()
    calls = []
    evidence = [{
        "id": "RULE",
        "clinicalExcerpt": "Content",
        "reasons": ["Reason"],
        "actions": ["Action"],
        "nutrition": [{"label": "Test nutrient", "value": 100}],
        "comparison": {"observed": 100},
    }]

    class StubModel:
        def open(self, request, timeout):
            assert request.full_url == "https://demo.example.com/v1/chat/completions"
            assert request.get_header("Authorization") == "Bearer synthetic-demo-key"
            payload = json.loads(request.data)
            assert payload["model"] == "demo-model"
            assert payload["response_format"] == {"type": "json_object"}
            calls.extend(json.loads(payload["messages"][-1]["content"]))
            return self

        def read(self, limit):
            answer = {
                "explanations": [{"id": "RULE", "reason": "Reason", "action": "Action"}]
            }
            return json.dumps(
                {"choices": [{"message": {"content": json.dumps(answer)}}]}
            ).encode()

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    monkeypatch.setattr(medical_llm, "build_opener", lambda *_: StubModel())
    assert medical_llm.explain(evidence) is None
    assert not calls
    assert medical_llm.explain(evidence, simulated=True) == {
        "RULE": {"reason": "Reason", "action": "Action"}
    }
    assert len(calls) == 1
    assert set(calls[0]) == {"id", "clinicalExcerpt", "reasons", "actions"}


def test_local_llm_explains_with_checked_indices(monkeypatch):
    monkeypatch.setattr(settings, "llm_provider", "local_llama")
    monkeypatch.setattr(
        settings, "local_medical_llm_api_key", SecretStr("local-test-key")
    )
    monkeypatch.setattr(settings, "local_llm_host", "127.0.0.1")
    monkeypatch.setattr(settings, "local_llm_port", 8082)
    monkeypatch.setattr(settings, "local_llm_model", "test-model")
    evidence = [{
        "id": "RULE",
        "reasons": ["First reason", "Second reason"],
        "actions": ["Action"],
        "nutrition": [{"value": 300}],
    }]
    selection = {"RULE": {"reason": 1, "action": 0}}

    class LocalModel:
        def open(self, request, timeout):
            assert request.full_url == "http://127.0.0.1:8082/v1/chat/completions"
            assert request.get_header("Authorization") == "Bearer local-test-key"
            payload = json.loads(request.data)
            assert payload["model"] == "test-model"
            schema = payload["response_format"]["schema"]
            assert schema["properties"]["RULE"]["properties"]["reason"]["enum"] == [
                0, 1
            ]
            assert json.loads(payload["messages"][-1]["content"]) == evidence
            return self

        def read(self, limit):
            return json.dumps(
                {"choices": [{"message": {"content": json.dumps(selection)}}]}
            ).encode()

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    monkeypatch.setattr(medical_llm, "build_opener", lambda *_: LocalModel())
    assert medical_llm.explain(evidence) == {
        "RULE": {"reason": "Second reason", "action": "Action"}
    }
    selection["RULE"]["reason"] = 4
    assert medical_llm.explain(evidence) is None


def test_nin_meal_backfills_only_supported_nutrition():
    items = [
        {"vietfood_food_id": f"NIN_F_{food}", "confirmed_weight_g": 100}
        for food in ("4083002", "4114", "8051002", "5028", "7086")
    ]
    metrics = {
        value["key"]: value
        for value in nutrition_service.calculate(items, include_estimates=True)
    }
    assert metrics["fatG"]["estimates"][0]["method"] == "dish_energy_ratio_mean"
    assert metrics["satFatG"]["estimates"][0]["method"] == "same_cut_fat_ratio"
    assert metrics["sodiumMg"]["value"] is None
    assert metrics["sodiumMg"]["knownItems"] == 3
    pickle_estimate = metrics["sodiumMg"]["estimates"][0]
    assert pickle_estimate["method"] == "related_dish_portion"
    assert pickle_estimate["value"] == 738.18
    assert metrics["sodiumMg"]["largestKnownContributor"]["value"] == 148.0
    assert metrics["sodiumMg"]["missingDishNames"] == [
        "Thịt lợn nửa nạc, nửa mỡ, nướng"
    ]
    assert metrics["addedSugarG"]["estimatedItems"] == 3
    assert metrics["addedSugarG"]["availableSubtotal"] == 0
    assert metrics["addedSugarG"]["value"] is None


@pytest.mark.integration
def test_ten_local_profiles_and_llm_fallback(monkeypatch):
    db = next(app.dependency_overrides[get_db]())
    dishes = {
        key: db.execute(
            """INSERT INTO FOOD_ITEM
               (name, kcal_per_100g, carb_per_100g, sodium_mg_per_100g,
                potassium_mg_per_100g, phosphorus_mg_per_100g, source_name, source_url)
               VALUES (%s,100,24,%s,%s,120,'Synthetic test','https://example.test')""",
            (f"Synthetic medical fixture {key}", sodium, potassium),
        ).lastrowid
        for key, sodium, potassium in (
            ("complete", 350, 200),
            ("high", 2100, 210),
            ("missing", None, None),
        )
    }
    monkeypatch.setattr(settings, "llm_provider", None)
    monkeypatch.setattr(
        settings, "medical_llm_url", "https://api.example.test/v1/chat/completions"
    )
    monkeypatch.setattr(settings, "medical_llm_model", "test-model")
    monkeypatch.setattr(settings, "medical_llm_api_key", SecretStr("synthetic-key"))
    model_calls, output = [], [None]

    class StubModel:
        def open(self, request, timeout):
            model_calls.append(json.loads(request.data))
            return self

        def read(self, limit):
            evidence = json.loads(model_calls[-1]["messages"][-1]["content"])
            answer = output[0] or {"explanations": [
                {
                    "id": rule["id"],
                    "reason": rule["reasons"][-1],
                    "action": rule["actions"][-1],
                }
                for rule in evidence
            ]}
            return json.dumps(
                {"choices": [{"message": {"content": json.dumps(answer)}}]}
            ).encode()

        def __enter__(self):
            return self

        def __exit__(self, *args):
            return False

    monkeypatch.setattr(medical_llm, "build_opener", lambda *_: StubModel())

    with TestClient(app) as client:
        token = client.post("/sessions").json()["token"]
        headers = {"Authorization": f"Bearer {token}"}
        household = client.post(
            "/households", headers=headers, json={"name": "Synthetic QA"}
        ).json()
        household_id = household["household_id"]

        def consent(**flags):
            response = client.put(
                "/consents",
                headers=headers,
                json={
                    "householdId": household_id,
                    "policyVersion": "0.1",
                    "consents": flags,
                },
            )
            assert response.status_code == 200, response.text

        consent(store_health_profile=True)
        paths = []
        for index, (conditions, age, dish, status, level, expected_rules) in enumerate(
            PROFILES
        ):
            created = client.post(
                "/members",
                headers=headers,
                json={
                    "householdId": household_id,
                    "name": f"Synthetic profile {index + 1:02}",
                    "age": age,
                    "conditions": [code for code in conditions if code != HTN],
                    "isSimulated": True,
                },
            )
            assert created.status_code == 201, created.text
            member = {"memberId": created.json()["data"]["memberId"]}
            if HTN in conditions:
                # main accepts only its current three disease groups. Historical
                # hypertension profiles remain readable, not newly selectable.
                db.execute(
                    "UPDATE MEMBER SET health_conditions = %s WHERE member_id = %s",
                    (json.dumps(conditions), member["memberId"]),
                )
            created = client.post(
                "/meals",
                headers=headers,
                json={
                    "householdId": household_id,
                    "memberIds": [member["memberId"]],
                    "items": [{"dishId": dishes[dish], "grams": 100}],
                },
            )
            assert created.status_code == 201, created.text
            endpoint = f"/meals/{created.json()['data']['mealId']}/medical-advice"
            paths.append((endpoint, member))
            response = client.post(endpoint, headers=headers, json=member)
            assert response.status_code == 200, response.text
            result = response.json()["data"]
            assert (result["status"], result["level"]) == (status, level), index
            assert [entry["id"] for entry in result["advice"]] == expected_rules
            assert all(entry["sources"] and entry["text"] for entry in result["advice"])
            if index == 2:
                assert result["advice"][0]["kind"] == "threshold_reached"
                assert result["advice"][0]["comparison"]["observed"] == 2100
                assert result["advice"][0]["comparison"]["period"] == "day"
                assert "nước chấm" in result["advice"][0]["text"]
            if index == 3:
                assert result["advice"][0]["kind"] == "insufficient_data"
                assert result["advice"][0]["tags"] == []
                assert result["advice"][0]["comparison"] is None
            if index == 7:
                assert "limit" not in result["advice"][0]["comparison"]
        assert not model_calls

        endpoint, same_member = paths[1]
        response = client.post(endpoint, headers=headers, json=paths[2][1])
        assert response.status_code == 404
        foreign_token = client.post("/sessions").json()["token"]
        response = client.post(
            endpoint,
            headers={"Authorization": f"Bearer {foreign_token}"},
            json=same_member,
        )
        assert response.status_code == 404
        consent(llm_explanation=True)
        meal_path = endpoint.removesuffix("/medical-advice")
        nutrition = client.get(f"{meal_path}/nutrition", headers=headers).json()["data"]
        explain = same_member | {
            "revision": nutrition["revision"], "explainWithLlm": True
        }
        assert client.post(endpoint, headers=headers, json=same_member).json()[
            "data"
        ]["generatedBy"] == "kb"
        incomplete_endpoint, incomplete_member = paths[3]
        incomplete_data = client.get(
            incomplete_endpoint.removesuffix("/medical-advice") + "/nutrition",
            headers=headers,
        ).json()["data"]
        assert client.post(
            incomplete_endpoint, headers=headers,
            json=incomplete_member | {
                "revision": incomplete_data["revision"], "explainWithLlm": True
            },
        ).json()[
            "data"
        ]["llmStatus"] == "incomplete_nutrition"
        assert not model_calls
        stale = explain | {"revision": nutrition["revision"] + 1}
        assert client.post(endpoint, headers=headers, json=stale).status_code == 409
        assert not model_calls

        consent(llm_explanation=False)
        assert client.post(endpoint, headers=headers, json=explain).json()[
            "data"
        ]["llmStatus"] == "consent_required"
        assert not model_calls
        consent(llm_explanation=True)
        response = client.post(endpoint, headers=headers, json=explain).json()[
            "data"
        ]
        assert (
            response["generatedBy"] == "llm_explained"
            and response["level"] is None
        )
        request_text = json.dumps(model_calls[0])
        assert "Synthetic profile" not in request_text and token not in request_text
        assert "memberId" not in request_text and "householdId" not in request_text
        output[0] = {"explanations": [
            {
                "id": "HTN_SODIUM",
                "reason": response["advice"][0]["reason"],
                "action": "fake advice",
            }
        ]}
        fallback = client.post(endpoint, headers=headers, json=explain).json()[
            "data"
        ]
        assert (
            fallback["generatedBy"] == "kb" and fallback["llmStatus"] == "unavailable"
        )
        assert (
            fallback["level"] is None
            and fallback["advice"][0]["text"] != "fake advice"
        )

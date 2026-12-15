import json
import logging
from collections import OrderedDict
from urllib.error import HTTPError

import pytest
from pydantic import SecretStr

from app.core.config import settings
from app.core.llm_privacy import redact_secrets
from app.services import llm_providers as llm
from app.services import local_explanation, meal_guidance, medical_llm

MESSAGES = [{"role": "user", "content": "Synthetic request"}]


@pytest.fixture
def managed_llm(monkeypatch):
    for field, value in {
        "llm_provider_order": "groq,gemini,local",
        "groq_api_key": SecretStr("fixture-only"),
        "groq_base_url": "https://groq.example.test/openai/v1",
        "groq_model": "auto",
        "openai_base_url": "https://gemini.example.test/v1",
        "openai_model": "fixture-gemini",
        "openai_api_key": SecretStr("fixture-gemini-only"),
        "llm_timeout_s": 4,
        "llm_max_retries": 1,
    }.items():
        monkeypatch.setattr(settings, field, value)
    monkeypatch.setattr(llm, "_CACHE", OrderedDict())
    monkeypatch.setattr(llm, "_MODELS", OrderedDict())
    monkeypatch.setattr(llm, "_CIRCUITS", {})
    monkeypatch.setattr(llm, "_MODEL_COOLDOWNS", {})


def _reply(content):
    return {"choices": [{"message": {"content": json.dumps(content)}}]}


def test_authenticated_discovery_and_repeat_cache(managed_llm, monkeypatch):
    requests = []

    def exchange(service, endpoint, payload, timeout):
        requests.append(endpoint.rsplit("/", 1)[-1])
        assert service.name == "groq"
        assert 0 < timeout <= settings.llm_timeout_s
        if payload is None:
            assert service.keys
            return {
                "data": [
                    {"id": llm.GROQ_AUTO_MODELS[0], "active": False},
                    {"id": llm.GROQ_AUTO_MODELS[1], "active": True},
                    {"id": "unrelated-model"},
                ]
            }
        assert payload["model"] == llm.GROQ_AUTO_MODELS[1]
        return _reply({"message": "Xin chào"})

    monkeypatch.setattr(llm, "_exchange", exchange)
    first = llm.complete(
        "fixture", MESSAGES, lambda x: x.get("message"), cache_scope=11
    )
    assert first.llm_provider == "groq"
    assert first.llm_model == llm.GROQ_AUTO_MODELS[1]
    assert not first.fallback_reason
    repeated = llm.complete(
        "fixture", MESSAGES, lambda x: x.get("message"), cache_scope=11
    )
    different_profile = llm.complete(
        "fixture", MESSAGES, lambda x: x.get("message"), cache_scope=12
    )
    assert repeated.value == different_profile.value == first.value
    assert repeated.latency_ms == 0
    assert requests == ["models", "completions", "completions"]


def test_groq_auto_model_fails_over_to_secondary_on_rate_limit(
    managed_llm, monkeypatch
):
    attempted = []

    def exchange(service, endpoint, payload, timeout):
        if payload is None:
            return {
                "data": [
                    {"id": llm.GROQ_AUTO_MODELS[0], "active": True},
                    {"id": llm.GROQ_AUTO_MODELS[1], "active": True},
                ]
            }
        attempted.append(payload["model"])
        if payload["model"] == llm.GROQ_AUTO_MODELS[0]:
            raise llm.ProviderError("rate_limited", 600)
        return _reply({"message": "Xin chào"})

    monkeypatch.setattr(llm, "_exchange", exchange)
    result = llm.complete("fixture", MESSAGES, lambda x: x.get("message"))
    assert result.llm_provider == "groq"
    assert result.llm_model == llm.GROQ_AUTO_MODELS[1]
    assert result.value == "Xin chào"
    assert attempted == list(llm.GROQ_AUTO_MODELS)


@pytest.mark.parametrize(
    ("reason", "attempts", "min_wait"),
    [
        ("unauthorized", 1, 0),
        ("permission_denied", 1, 0),
        ("rate_limited", 2, 0.75),
        ("timed_out", 2, 0.25),
        ("provider_unavailable", 2, 0.25),
        ("invalid_response", 1, 0),
    ],
)
def test_retry_and_fallback_follow_configured_order(
    managed_llm, monkeypatch, reason, attempts, min_wait
):
    requests, waits = [], []

    def exchange(service, endpoint, payload, timeout):
        if payload is None:
            return {"data": [{"id": llm.GROQ_AUTO_MODELS[0]}]}
        requests.append(service.name)
        if service.name == "groq":
            if reason == "invalid_response":
                return {"choices": [{"message": {"content": "{bad json"}}]}
            raise llm.ProviderError(reason, 0.75 if reason == "rate_limited" else 0)
        return _reply({"message": "Xin chào"})

    monkeypatch.setattr(llm, "_exchange", exchange)
    monkeypatch.setattr(llm.time, "sleep", waits.append)
    monkeypatch.setattr(llm.random, "uniform", lambda start, end: 0.07)
    result = llm.complete("fixture", MESSAGES, lambda x: x.get("message"))
    assert requests == ["groq"] * attempts + ["gemini"]
    assert waits == ([min_wait + 0.07] if attempts == 2 else [])
    assert llm.metadata(result) | {"latency_ms": 0} == {
        "llm_provider": "gemini",
        "llm_model": "fixture-gemini",
        "latency_ms": 0,
        "fallback_reason": f"groq:{reason}",
        "guardrails": None,
    }


def test_http_status_does_not_retry_auth_or_forward_error_body(
    managed_llm, monkeypatch
):
    class Opener:
        calls = 0

        def open(self, request, **kwargs):
            self.calls += 1
            assert request.get_header("Authorization")
            assert request.get_header("User-agent") == "NutriPlan/0.1"
            raise HTTPError(request.full_url, 403, "private upstream details", {}, None)

    opener = Opener()
    monkeypatch.setattr(llm, "build_opener", lambda *_: opener)
    monkeypatch.setattr(
        settings, "groq_api_key", SecretStr("fixture-first,fixture-backup")
    )
    provider = llm.provider("groq")
    with pytest.raises(llm.ProviderError, match="permission_denied") as exc:
        llm._exchange(provider, provider.endpoint, {"one": 1}, 1)
    assert opener.calls == 1
    assert "private upstream details" not in str(exc.value)


def test_long_retry_after_and_local_outage_trip_circuit(managed_llm, monkeypatch):
    requests = []
    checks = []

    def exchange(service, *args):
        requests.append(service.name)
        raise llm.ProviderError("rate_limited", 60)

    def refused(address, timeout):
        checks.append(timeout)
        raise ConnectionRefusedError

    monkeypatch.setattr(settings, "openai_api_key", None)
    monkeypatch.setattr(llm, "_exchange", exchange)
    monkeypatch.setattr(llm.socket, "create_connection", refused)
    for _ in range(2):
        result = llm.complete("fixture", MESSAGES, lambda x: x.get("message"))
        assert result.llm_provider == "kb_fallback"
        assert (
            result.fallback_reason
            == "groq:rate_limited,gemini:not_configured,local:local_unavailable"
        )
    assert checks == [0.35]
    assert requests == ["groq"]


def test_smoke_makes_one_completion_even_with_cached_answer(managed_llm, monkeypatch):
    requests = []

    def exchange(service, endpoint, payload, timeout):
        assert service.name == "groq"
        if payload is None:
            return {"data": [{"id": llm.GROQ_AUTO_MODELS[0]}]}
        requests.append(service.name)
        return _reply({"message": "Xin chào"})

    monkeypatch.setattr(llm, "_exchange", exchange)
    assert llm.smoke().llm_provider == "groq"
    assert llm.smoke().llm_provider == "groq"
    assert requests == ["groq", "groq"]


def test_prompt_contains_rag_evidence_without_person_identifiers(
    managed_llm, monkeypatch
):
    captured = {}

    def complete(operation, messages, validate, **options):
        captured.update(json.loads(messages[1]["content"])["context"])
        assert options["cache_scope"] == 91842
        return llm.Completion()

    monkeypatch.setattr(llm, "complete", complete)
    local_explanation.generate_rag_explanation(
        {
            "profile": {
                "user_id": "synthetic-user-91842",
                "fullName": "Người Thử Mẫu",
                "email": "user@example.test",
                "conditions": ["hypertension"],
            },
            "note": (
                "Người Thử Mẫu, user@example.test, 090 123 4567; "
                "địa chỉ: số nhà 12 đường Mẫu"
            ),
            "retrievedChunks": ["HTN_VN_CONDIMENTS_SODIUM"],
            "missingNutrients": ["potassiumMg"],
            "dishes": [{"dish": "Bún chả cá"}],
        },
        ["HTN_SODIUM"],
        ["HTN_VN_CONDIMENTS_SODIUM"],
        cache_scope=91842,
    )
    assert captured["profile"] == {"conditions": ["hypertension"]}
    for identifier in (
        "Người Thử Mẫu",
        "synthetic-user-91842",
        "user@example.test",
        "090 123 4567",
        "đường Mẫu",
    ):
        assert identifier not in repr(captured)
    assert captured["retrievedChunks"] == ["HTN_VN_CONDIMENTS_SODIUM"]
    assert captured["missingNutrients"] == ["potassiumMg"]
    assert captured["dishes"] == [{"dish": "Bún chả cá"}]


def test_redaction_masks_common_patterns_and_known_secrets():
    fake_values = [
        "gsk_" + "x" * 30,
        "AIza" + "x" * 30,
        "sk-" + "x" * 30,
        "opaque-credential",
    ]
    text = " | ".join([*fake_values, "Bearer header-fixture", "token=query-fixture"])
    assert redact_secrets(text, (fake_values[-1],)) == " | ".join(["[redacted]"] * 6)


def test_meal_guardrails_emit_kb_fallback_on_generated_fabrication(
    managed_llm, monkeypatch, caplog
):
    def exchange(service, endpoint, payload, timeout):
        if payload is None:
            return {"data": [{"id": llm.GROQ_AUTO_MODELS[0]}]}
        return _reply(
            {
                "explanation": "Bữa này có chứa 88888 mg kali. Hãy tự tăng liều thuốc.",
                "primaryAdviceId": "HTN_SODIUM",
                "citedIds": ["HTN_SODIUM"],
            }
        )

    monkeypatch.setattr(llm, "_exchange", exchange)
    with caplog.at_level(logging.INFO, logger=llm.logger.name):
        result = meal_guidance.explain(
            {"age": 52, "health_conditions": ["hypertension"], "allergies": []},
            {
                "knownTotals": {"kcal": 400},
                "missingNutrients": ["potassiumMg"],
                "items": [],
            },
            90,
        )
    assert result["generatedBy"] == "template"
    assert not result["guardrails"]["passed"]
    assert "88888" not in result["explanation"]
    assert "llm_provider" not in result
    assert '"llm_provider": "kb_fallback"' in caplog.text
    assert "groq:guardrails_rejected" in caplog.text


def test_medical_selection_uses_closed_set_and_same_guardrails(
    managed_llm, monkeypatch, caplog
):
    def exchange(service, endpoint, payload, timeout):
        if payload is None:
            return {"data": [{"id": llm.GROQ_AUTO_MODELS[0]}]}
        context = json.loads(payload["messages"][1]["content"])
        assert context[0]["retrievedChunks"][0]["chunkId"] == "HTN_VN_CONDIMENTS_SODIUM"
        assert "member_id" not in context[0]
        structured_format = payload["response_format"]["json_schema"]
        assert structured_format["strict"] is True
        properties = structured_format["schema"]["properties"]["RULE"]["properties"]
        assert properties["reason"]["enum"] == [0, 1]
        assert properties["action"]["enum"] == [0]
        return _reply({"RULE": {"reason": 1, "action": 0}})

    monkeypatch.setattr(llm, "_exchange", exchange)
    with caplog.at_level(logging.INFO, logger=llm.logger.name):
        result = medical_llm.explain(
            [
                {
                    "id": "RULE",
                    "member_id": 222,
                    "nutrition": [],
                    "reasons": [
                        "Theo dõi khẩu phần.",
                        "Gia vị có thể góp phần làm tăng natri.",
                    ],
                    "actions": ["Đối chiếu với kế hoạch ăn đã được tư vấn."],
                    "missingNutrients": ["potassiumMg"],
                    "retrievedChunks": [
                        {
                            "chunkId": "HTN_VN_CONDIMENTS_SODIUM",
                            "text": "Theo dõi natri.",
                        }
                    ],
                }
            ]
        )
    assert result["RULE"]["reason"] == "Gia vị có thể góp phần làm tăng natri."
    assert '"llm_provider": "groq"' in caplog.text
    assert '"guardrails": "passed"' in caplog.text

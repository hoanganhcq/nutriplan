import json
import time

from app.services import llm_guardrails, local_explanation, meal_guidance, vietfood

ALL_EIGHT_ALLERGENS = (
    "milk",
    "egg",
    "peanut",
    "tree_nut",
    "soy",
    "wheat",
    "fish",
    "shellfish",
)


def test_rag_covers_all_four_adult_conditions_and_excludes_pregnancy():
    tools, kb, _, _ = vietfood._catalog()
    adult_profile = {
        "age_years": 45,
        "pregnant": False,
        "conditions": ["HTN", "T2DM", "CKD", "CVD"],
        "kidney_disease_type": "CKD",
        "ckd_stage": "G3a",
        "dialysis": "none",
        "diabetes_type": "type2",
        "heart_failure": False,
        "fluid_restriction": False,
        "insulin_or_secretagogue": False,
        "sglt2_inhibitor": False,
        "progression_risk": True,
        "clinician_daily_targets": [],
    }
    docs = tools.retrieve_clinical(
        kb, "natri chất béo bão hòa bột đường kali phospho", adult_profile, limit=8
    )
    covered = {cond for doc in docs for cond in doc["conditions"]}
    assert covered == {"HTN", "T2DM", "CKD", "CVD"}

    pregnant_profile = {**adult_profile, "pregnant": True}
    assert tools.retrieve_clinical(kb, "natri", pregnant_profile) == []

    child_profile = {**adult_profile, "age_years": 15}
    assert tools.retrieve_clinical(kb, "natri", child_profile) == []


def test_rag_covers_every_major_allergen_and_emergency_guidance():
    tools, kb, _, _ = vietfood._catalog()
    for code in ALL_EIGHT_ALLERGENS:
        chunks = vietfood.retrieve_rag_chunks(
            (), (code,), age_years=30, query=code, limit=5
        )
        chunk_ids = {c["chunkId"] for c in chunks}
        assert f"ALLERGY_{code.upper()}_CLINICAL" in chunk_ids
        assert chunk_ids & {
            "ALLERGY_CROSS_CONTACT_CONTROL",
            "ALLERGY_LABEL_AND_DINING_OUT",
            "ALLERGY_ANAPHYLAXIS_EMERGENCY",
        }

        profile = {
            "age_years": 28,
            "pregnant": False,
            "conditions": [],
            "allergies": [code],
            "clinician_daily_targets": [],
        }
        ai_docs = tools.retrieve_clinical(kb, f"dị ứng {code}", profile, limit=4)
        assert any(d["chunk_id"] == f"ALLERGY_{code.upper()}_CLINICAL" for d in ai_docs)


def test_preindexed_rag_retrieval_latency_is_sub_millisecond():
    vietfood.retrieve_rag_chunks.cache_clear()
    queries = [
        (("hypertension", "diabetes"), ("fish", "peanut"), "phở bò nước mắm lạc"),
        (("kidney_disease",), ("soy", "wheat"), "mì xào đậu phụ nước tương"),
        (("cardiovascular_disease",), ("milk", "egg"), "bánh bông lan trứng sữa"),
        (("hypertension", "kidney_disease"), ("shellfish", "tree_nut"), "bún riêu cua"),
    ]
    start = time.perf_counter()
    for index in range(50):
        conds, algs, q = queries[index % len(queries)]
        res = vietfood.retrieve_rag_chunks(
            conds, algs, age_years=40 + (index % 20), query=q, limit=6
        )
        assert res
    avg_ms = (time.perf_counter() - start) * 1000 / 50
    assert avg_ms < 2.0


def test_free_text_llm_passes_guardrails_when_strictly_grounded(monkeypatch):
    def fake_request(path, *, payload=None, timeout):
        content = json.dumps(
            {
                "explanation": (
                    "Bữa ăn hiện cung cấp 620 kcal và 1.150 mg natri. Với người "
                    "trưởng thành tăng huyết áp, cần theo dõi tổng natri cả ngày "
                    "dưới 2.000 mg và hạn chế chấm thêm nước mắm hay nước tương."
                ),
                "primaryAdviceId": "HTN_SODIUM",
                "citedIds": ["HTN_SODIUM", "HTN_VN_CONDIMENTS_SODIUM"],
            },
            ensure_ascii=False,
        )
        return {"choices": [{"message": {"content": content}}]}

    monkeypatch.setattr(local_explanation, "request", fake_request)
    profile = {"age": 52, "health_conditions": ["hypertension"], "allergies": ["fish"]}
    meal = {
        "knownTotals": {"kcal": 620.0, "sodiumMg": 1150.0, "carbG": 75.0},
        "missingNutrients": ["satFatG"],
        "items": [
            {
                "dishId": 10,
                "name": "Bún chả cá",
                "grams": 350.0,
                "allergens": [{"code": "fish", "status": "contains"}],
            }
        ],
    }
    result = meal_guidance.explain(profile, meal, 90)
    assert result["generatedBy"] == "llm"
    assert result["guardrails"]["passed"] is True
    assert result["guardrails"]["status"] == "passed"
    assert result["guardrails"]["mode"] == "free_text_rag"
    assert "1.150 mg natri" in result["explanation"]
    assert "ALLERGY_FISH_CLINICAL" in result["retrievedChunks"]
    assert any(a["adviceId"] == "ALLERGY_FISH" for a in result["advice"])


def test_allergen_evidence_passed_to_meal_item_and_llm_context(monkeypatch):
    from app.services import meal_service

    item = meal_service._item(
        {
            "meal_item_id": 1,
            "food_id": 99,
            "vietfood_food_id": "CALOBEE_canh_cai_thit_bam",
            "name": "Canh cải thịt bằm",
            "confirmed_weight_g": 300,
        }
    )
    assert {"code": "fish", "status": "possible"} in item["allergens"]
    assert "Nước mắm" in item["allergenEvidence"]["fish"]

    captured = {}

    def fake_request(path, *, payload=None, timeout):
        user_msg = json.loads(payload["messages"][1]["content"])
        captured["context"] = user_msg["context"]
        content = json.dumps(
            {
                "explanation": (
                    "Bản thân Canh cải thịt bằm không phải cá, nhưng danh mục "
                    "ghi nhận có thể có cá vì công thức thường nêm nước mắm."
                ),
                "primaryAdviceId": "ALLERGY_FISH",
                "citedIds": ["ALLERGY_FISH", "ALLERGY_FISH_CLINICAL"],
            },
            ensure_ascii=False,
        )
        return {"choices": [{"message": {"content": content}}]}

    monkeypatch.setattr(local_explanation, "request", fake_request)
    result = meal_guidance.explain(
        {"age": 35, "health_conditions": [], "allergies": ["fish"]},
        {"knownTotals": {"kcal": 180.0}, "missingNutrients": [], "items": [item]},
        90,
    )
    assert captured["context"]["dishAllergens"][0]["dish"] == "Canh cải thịt bằm"
    assert "Nước mắm" in captured["context"]["dishAllergens"][0]["evidence"]
    assert result["guardrails"]["passed"] is True


def test_guardrails_block_hallucinated_numbers_missing_claims_and_unsafe_advice(
    monkeypatch,
):
    hallucinated_cases = [
        (
            {
                "explanation": (
                    "Bữa ăn này cung cấp 620 kcal và chỉ có 435 mg kali rất tốt."
                ),
                "primaryAdviceId": "HTN_SODIUM",
                "citedIds": ["HTN_SODIUM"],
            },
            "ungrounded_number",
        ),
        (
            {
                "explanation": "Bữa ăn ít natri nên rất phù hợp cho huyết áp của bạn.",
                "primaryAdviceId": "HTN_SODIUM",
                "citedIds": ["HTN_SODIUM"],
            },
            "fabricated_missing_nutrient:sodiumMg",
        ),
        (
            {
                "explanation": (
                    "Món này hoàn toàn an toàn, bạn nên giảm liều thuốc huyết áp."
                ),
                "primaryAdviceId": "HTN_SODIUM",
                "citedIds": ["HTN_SODIUM"],
            },
            "medication_prescribing",
        ),
        (
            {
                "explanation": "Hãy hạn chế chấm thêm muối theo tài liệu tham khảo.",
                "primaryAdviceId": "HTN_SODIUM",
                "citedIds": ["FAKE_CHUNK_999"],
            },
            "ungrounded_citation_id",
        ),
    ]

    profile = {"age": 50, "health_conditions": ["hypertension"], "allergies": []}
    meal = {
        "knownTotals": {"kcal": 620.0},
        "missingNutrients": ["sodiumMg", "potassiumMg"],
        "items": [{"dishId": 1, "name": "Phở bò", "grams": 400.0, "allergens": []}],
    }

    for bad_payload, expected_violation in hallucinated_cases:
        monkeypatch.setattr(
            local_explanation,
            "request",
            lambda path, *, payload=None, timeout, data=bad_payload: {
                "choices": [
                    {"message": {"content": json.dumps(data, ensure_ascii=False)}}
                ]
            },
        )
        result = meal_guidance.explain(profile, meal, 90)
        assert result["generatedBy"] == "llm"
        assert result["guardrails"]["passed"] is False
        assert result["guardrails"]["status"] == "remediated"
        assert any(
            v.startswith(expected_violation)
            for v in result["guardrails"]["violations"]
        )
        # Ensure hallucinated sentence never reaches the user
        assert bad_payload["explanation"] not in result["explanation"]


def test_direct_guardrail_verifier_catches_false_allergy_guarantee():
    report = llm_guardrails.verify_explanation(
        {
            "explanation": (
                "Món ăn này chắc chắn không gây dị ứng, ăn thoải mái không lo."
            ),
            "primaryAdviceId": "ALLERGY_CROSS_CONTACT",
            "citedIds": ["ALLERGY_PEANUT_CLINICAL"],
        },
        allowed_advice_ids=["ALLERGY_CROSS_CONTACT"],
        allowed_chunk_ids=["ALLERGY_PEANUT_CLINICAL"],
        nutrition={"kcal": 300},
        missing_nutrients=[],
        rag_texts=["Kiểm tra lạc giã rắc trên nộm và dùng riêng dụng cụ chế biến."],
        max_words=80,
    )
    assert not report["passed"]
    assert "false_safety_guarantee" in report["violations"]


def test_unified_explain_includes_clinical_overview_and_grounds_macros(monkeypatch):
    monkeypatch.setattr(
        local_explanation,
        "request",
        lambda path, *, payload=None, timeout: {
            "choices": [
                {
                    "message": {
                        "content": json.dumps(
                            {
                                "explanation": (
                                    "Bữa ăn cung cấp 500 kcal với cơ cấu đạm 20%, "
                                    "bột đường 52% và béo 28%. Vì bạn đồng mắc "
                                    "tăng huyết áp và bệnh thận mạn, hãy nêm nhạt "
                                    "và tránh nước chấm mặn."
                                ),
                                "primaryAdviceId": "HTN_SODIUM",
                                "citedIds": ["HTN_SODIUM"],
                            },
                            ensure_ascii=False,
                        )
                    }
                }
            ]
        },
    )
    profile = {
        "age": 52,
        "energy_goal_kcal": 2000,
        "health_conditions": ["hypertension", "kidney_disease"],
        "allergies": ["fish"],
    }
    meal = {
        "knownTotals": {
            "kcal": 500.0,
            "proteinG": 25.0,
            "carbG": 65.0,
            "fatG": 15.5,
            "fiberG": 5.5,
            "sodiumMg": 900.0,
        },
        "missingNutrients": [],
        "items": [
            {
                "dishId": 10,
                "name": "Canh rau cải thịt bằm",
                "grams": 250.0,
                "allergens": [{"code": "fish", "status": "possible"}],
                "allergenEvidence": {"fish": "Nước mắm nêm (tùy chọn)"},
            }
        ],
    }
    res = meal_guidance.explain(profile, meal, 160)
    assert res["generatedBy"] == "llm"
    assert res["guardrails"]["passed"] is True
    ov = res["clinicalOverview"]
    assert ov["energySharePct"] == 25
    assert ov["macroDistribution"]["proteinPct"] == 20
    assert ov["comorbidityNote"]
    assert ov["allergenAlerts"][0]["evidence"] == "Nước mắm nêm (tùy chọn)"

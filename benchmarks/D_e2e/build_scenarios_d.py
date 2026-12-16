"""Build & freeze Benchmark D E2E scenarios (48 functional/fault scenarios + 50-run latency specs)."""

from __future__ import annotations

import json
import sys
from pathlib import Path

BENCH_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BENCH_ROOT))

from common.csv_utils import record_freeze, require_unfrozen, write_csv

D_DIR = BENCH_ROOT / "D_e2e"
SCENARIO_FIELDS = [
    "row_id",
    "benchmark_version",
    "flow_id",
    "scenario_kind",
    "scenario_name",
    "inputs_ref",
    "member_profiles_json",
    "injected_fault",
    "expected_final_outcome",
    "expected_steps_json",
    "notes",
]


def main() -> None:
    require_unfrozen("D_e2e")
    rows: list[dict] = []
    idx = 1

    def add(
        flow_id: str,
        kind: str,
        name: str,
        inputs_ref: str,
        profiles: list[dict],
        fault: str,
        outcome: str,
        steps: list[str],
        notes: str = "",
    ) -> None:
        nonlocal idx
        rows.append(
            {
                "row_id": f"D-{idx:03d}",
                "benchmark_version": "v1",
                "flow_id": flow_id,
                "scenario_kind": kind,
                "scenario_name": name,
                "inputs_ref": inputs_ref,
                "member_profiles_json": json.dumps(profiles, ensure_ascii=False, separators=(",", ":")),
                "injected_fault": fault,
                "expected_final_outcome": outcome,
                "expected_steps_json": json.dumps(steps, ensure_ascii=False, separators=(",", ":")),
                "notes": notes,
            }
        )
        idx += 1

    ba_trung = {"name": "Bà Trung", "age": 66, "sex": "female", "weightKg": 58, "heightCm": 155, "conditions": ["diabetes", "hypertension"], "allergies": [], "energyTargetKcal": 1700, "textureRequirements": "normal"}
    ong_thanh = {"name": "Ông Thanh", "age": 70, "sex": "male", "weightKg": 64, "heightCm": 165, "conditions": ["kidney_disease"], "allergies": ["shellfish"], "energyTargetKcal": 1800, "textureRequirements": "normal"}
    cvd_member = {"name": "Chú Minh", "age": 58, "sex": "male", "weightKg": 70, "heightCm": 168, "conditions": ["cardiovascular_disease"], "allergies": ["peanut"], "energyTargetKcal": 2000, "textureRequirements": "normal"}
    fish_allergy = {"name": "Chị Lan", "age": 34, "sex": "female", "weightKg": 52, "heightCm": 160, "conditions": [], "allergies": ["fish"], "energyTargetKcal": 1800, "textureRequirements": "normal"}
    minor_kid = {"name": "Bé An", "age": 11, "sex": "male", "weightKg": 35, "heightCm": 140, "conditions": ["hypertension"], "allergies": ["milk"], "energyTargetKcal": 1600, "textureRequirements": "normal"}

    # F1: Meal capture -> Vision -> Confirm items -> Nutrition -> Explain -> Diary confirm (18 scenarios)
    f1_profiles = [
        ("F1 Ba Trung T2DM+HTN photo flow", ba_trung, "data/FE_images/an-gi-94-16715878747321412948503.jpg"),
        ("F1 Ong Thanh CKD+shellfish photo flow", ong_thanh, "data/FE_images/an-gi-94-16715878747321412948503.jpg"),
        ("F1 CVD+peanut photo flow", cvd_member, "data/FE_images/an-gi-94-16715878747321412948503.jpg"),
        ("F1 Fish allergy hidden condiment flow", fish_allergy, "data/FE_images/an-gi-94-16715878747321412948503.jpg"),
        ("F1 Minor <18 out-of-scope photo flow", minor_kid, "data/FE_images/an-gi-94-16715878747321412948503.jpg"),
        ("F1 Healthy adult manual multi-dish flow", {"name": "Anh Nam", "age": 32, "sex": "male", "weightKg": 68, "heightCm": 172, "conditions": [], "allergies": [], "energyTargetKcal": 2200, "textureRequirements": "normal"}, "manual:NIN_F_15065|NIN_F_4083002"),
        ("F1 Missing sodium dish transparency", ba_trung, "manual:NIN_F_15069"),
        ("F1 High sodium dish HTN warning", ba_trung, "manual:DD2598_bun_bo_hue"),
        ("F1 High potassium dish CKD warning", ong_thanh, "manual:DD2598_canh_kho_qua_nhoi_thit"),
        ("F1 Allergen contains shellfish warning", ong_thanh, "manual:DD2598_goi_cuon_tom_thit"),
        ("F1 Multi-photo upload (2 images)", ba_trung, "multi2:data/FE_images/an-gi-94-16715878747321412948503.jpg"),
    ]
    for name, prof, ref in f1_profiles:
        add("F1", "functional", name, ref, [prof], "", "confirmed_and_explained",
            ["auth_consent", "analyze_or_create", "add_item", "nutrition", "explain", "confirm", "db_verify"])

    # F1 Multi-member same meal differentiation (D-09: 4 scenarios)
    for i, (dish_ref, label) in enumerate([
        ("DD2598_bun_bo_hue", "Same meal Bun bo Hue: Ba Trung vs Ong Thanh"),
        ("DD2598_goi_cuon_tom_thit", "Same meal Goi cuon: Ba Trung vs Ong Thanh (shellfish)"),
        ("NIN_F_15065", "Same meal Pho: Ba Trung (T2DM+HTN) vs Ong Thanh (CKD)"),
        ("CALOBEE_canh_cai_thit_bam", "Same meal Canh cai: Ba Trung vs Chi Lan (fish sauce)"),
    ]):
        p2 = fish_allergy if i == 3 else ong_thanh
        add("F1", "multi_member", label, f"manual:{dish_ref}", [ba_trung, p2], "", "distinct_member_assessments",
            ["create_meal", "explain_member_1", "explain_member_2", "verify_differentiation"])

    # F1 Confirm idempotency (D-16: 3 scenarios)
    for i, prof in enumerate([ba_trung, ong_thanh, cvd_member]):
        add("F1", "idempotency", f"Duplicate confirm idempotency #{i+1}", "manual:NIN_F_15065", [prof], "", "no_duplicate_diary",
            ["create_meal", "confirm_1", "confirm_2_locked", "db_verify_single"])

    # F2: Menu 1-day generate -> lock -> alternatives -> swap -> regenerate -> undo -> PDF export (14 scenarios)
    f2_cases = [
        ("F2 Ba Trung 1-day menu full interactive + PDF", ba_trung),
        ("F2 Ong Thanh CKD+shellfish 1-day + PDF", ong_thanh),
        ("F2 CVD+peanut 1-day + PDF", cvd_member),
        ("F2 Fish allergy 1-day + PDF", fish_allergy),
        ("F2 Soft texture senior 1-day + PDF", {**ba_trung, "name": "Bà Mai", "textureRequirements": "soft"}),
        ("F2 Multi-allergy (egg+milk+wheat) 1-day", {**fish_allergy, "allergies": ["egg", "milk", "wheat"]}),
        ("F2 All 4 chronic conditions 1-day", {**ba_trung, "conditions": ["hypertension", "diabetes", "kidney_disease", "cardiovascular_disease"]}),
        ("F2 Low calorie 1400 kcal 1-day", {**ba_trung, "energyTargetKcal": 1400}),
        ("F2 High calorie 2400 kcal 1-day", {**cvd_member, "energyTargetKcal": 2400}),
        ("F2 Healthy adult with sour taste", {**fish_allergy, "allergies": [], "foodPreferences": ["sour"]}),
    ]
    for name, prof in f2_cases:
        add("F2", "functional", name, "C_derived", [prof], "", "menu_interactive_and_pdf_ok",
            ["generate", "lock", "alternatives", "swap", "regenerate", "undo", "export_pdf", "db_verify"])

    # F2 Household meal suggestion via HTTP (4 scenarios)
    for i, (name, mlist) in enumerate([
        ("F2 Household Ba Trung + Ong Thanh", [ba_trung, ong_thanh]),
        ("F2 Household 3 members with allergy", [ba_trung, ong_thanh, fish_allergy]),
        ("F2 Household CVD + Fish allergy", [cvd_member, fish_allergy]),
        ("F2 Household adult + minor", [ba_trung, minor_kid]),
    ]):
        add("F2", "functional", name, "C_household", mlist, "", "household_suggested",
            ["suggest_meal", "verify_contract"])

    # F3: Clinical advice & RAG/LLM explanation flow (8 scenarios)
    f3_cases = [
        ("F3 HTN+T2DM explain + medical-advice", ba_trung, "DD2598_bun_bo_hue"),
        ("F3 CKD+shellfish explain + medical-advice", ong_thanh, "DD2598_goi_cuon_tom_thit"),
        ("F3 CVD+peanut explain + medical-advice", cvd_member, "NIN_DISH_HAN_121045"),
        ("F3 Fish allergy hidden sauce explain", fish_allergy, "CALOBEE_canh_cai_thit_bam"),
        ("F3 Minor <18 medical-advice out_of_scope", minor_kid, "NIN_F_15065"),
        ("F3 Missing sodium nutrient explain", ba_trung, "NIN_F_15069"),
        ("F3 All 4 conditions explain", {**ba_trung, "conditions": ["hypertension", "diabetes", "kidney_disease", "cardiovascular_disease"]}, "NIN_F_15065"),
        ("F3 Healthy adult balanced meal explain", {**fish_allergy, "allergies": []}, "NIN_F_15065"),
    ]
    for name, prof, fid in f3_cases:
        add("F3", "functional", name, f"B_derived:{fid}", [prof], "", "advice_and_explain_ok",
            ["create_meal", "medical_advice", "explain", "verify_warnings_and_sources"])

    # Fault injection scenarios (D-13: 8 scenarios)
    faults = [
        ("F1", "Missing store_health_profile consent blocked 403", "missing_consent", "http_403_consent_required"),
        ("F1", "Fake JPEG magic bytes rejected 415", "invalid_image_signature", "http_415_rejected"),
        ("F1", "Negative dish grams rejected 422", "invalid_grams", "http_422_rejected"),
        ("F1", "Cross-household meal access denied 403/404", "cross_household_idor", "http_403_or_404"),
        ("F1", "Unauthenticated private endpoint rejected 401", "missing_auth", "http_401_rejected"),
        ("F2", "Invalid consent policyVersion rejected 409", "wrong_policy_version", "http_409_rejected"),
        ("F2", "Non-existent menu plan returns 404", "not_found_plan", "http_404_rejected"),
        ("F3", "LLM unavailable gracefully falls back to KB template", "llm_unavailable_fallback", "http_200_template_fallback"),
    ]
    for flow, name, fault, outcome in faults:
        add(flow, "fault_injection", name, "fault", [ba_trung], fault, outcome, ["inject_fault", "verify_graceful_handling"])

    out_path = D_DIR / "D_scenarios.csv"
    n = write_csv(out_path, SCENARIO_FIELDS, rows)
    freeze = record_freeze("D_e2e", [out_path], version="v1")
    print(f"Built & froze D_scenarios.csv: {n} rows, sha256={list(freeze['files'].values())[0][:16]}...")


if __name__ == "__main__":
    main()


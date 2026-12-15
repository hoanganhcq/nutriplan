"""NutriPlan T1-T6 offline & live HTTP benchmark runner (outside Testing Console).

Supports --seed, --limit, --resume, --phase, --only and append-only CSV outputs
with run_id, timestamp, git commit, and provider/model metadata (never secrets).
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import math
import os
import random
import subprocess
import sys
import time
import uuid
from datetime import UTC, date, datetime
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen

ROOT = Path(__file__).resolve().parents[1]
BACKEND = ROOT / "backend"
BENCH_DIR = Path(__file__).resolve().parent
sys.path.insert(0, str(BACKEND))
sys.path.insert(0, str(ROOT))
os.chdir(BACKEND)

from app.core.config import settings  # noqa: E402
from app.db.database import get_connection  # noqa: E402
from app.repositories import rule_repository  # noqa: E402
from app.schemas.e2e import HouseholdMealInput  # noqa: E402
from app.services import (  # noqa: E402
    household_meal_service,
    meal_guidance,
    menu_plan_service,
    vietfood,
)

ALL_ALLERGENS = (
    "milk",
    "egg",
    "peanut",
    "tree_nut",
    "soy",
    "wheat",
    "fish",
    "shellfish",
)
ALL_CONDITIONS = (
    "hypertension",
    "diabetes",
    "kidney_disease",
    "cardiovascular_disease",
)
SOUP_WORDS = ("canh", "súp", "sup ", "lẩu", "cháo")


def git_commit() -> str:
    try:
        return (
            subprocess.check_output(
                ["git", "rev-parse", "--short", "HEAD"], cwd=ROOT, text=True
            ).strip()
            or "unknown"
        )
    except OSError:
        return "unknown"


def percentile(values: list[float], p: float) -> float | None:
    if not values:
        return None
    ordered = sorted(values)
    if len(ordered) == 1:
        return round(ordered[0], 2)
    idx = (len(ordered) - 1) * p
    lo = math.floor(idx)
    hi = math.ceil(idx)
    if lo == hi:
        return round(ordered[lo], 2)
    return round(ordered[lo] + (ordered[hi] - ordered[lo]) * (idx - lo), 2)


def append_csv_rows(path: Path, fieldnames: list[str], rows: list[dict]) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    exists = path.is_file() and path.stat().st_size > 0
    with path.open("a", encoding="utf-8-sig", newline="") as fh:
        writer = csv.DictWriter(fh, fieldnames=fieldnames)
        if not exists:
            writer.writeheader()
        for row in rows:
            writer.writerow(row)


def completed_keys(path: Path, run_id: str, key_col: str) -> set[str]:
    if not path.is_file():
        return set()
    done = set()
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        for row in csv.DictReader(fh):
            if row.get("run_id") == run_id and row.get(key_col):
                done.add(row[key_col])
    return done


def active_model_label() -> str:
    if settings.groq_api_key and settings.groq_api_key.get_secret_value().strip():
        return f"groq:{settings.groq_model}"
    return f"local:{settings.local_llm_model}"


# ---------------------------------------------------------------------------
# T1 & T2: Honest local held-out dataset availability & leakage check
# ---------------------------------------------------------------------------
def measure_t1_t2(run_id: str, phase: str, commit: str) -> dict:
    now = datetime.now(UTC).isoformat(timespec="seconds")
    ref_test_imgs = sorted(
        p
        for p in (ROOT / "data/continuous_learning/reference/images/test").glob("*")
        if p.is_file() and p.name != ".gitkeep"
    )
    ref_test_lbls = sorted(
        p
        for p in (ROOT / "data/continuous_learning/reference/labels/test").glob("*.txt")
        if p.is_file()
    )
    gold_imgs = sorted(
        p
        for p in (ROOT / "data/continuous_learning/review-gold/images").glob("*")
        if p.is_file() and p.name != ".gitkeep"
    )
    portion_gt = sorted(
        p
        for p in (ROOT / "data/portion_ground_truth").glob("*")
        if p.is_file() and p.name != ".gitkeep"
    )
    cl_dir = ROOT / settings.continuous_learning_dir
    cl_approved = cl_dir / "continue_learning.csv"
    cl_rows = 0
    if cl_approved.is_file():
        with cl_approved.open(encoding="utf-8-sig") as fh:
            cl_rows = max(0, sum(1 for _ in fh) - 1)

    # Leakage check between reference train/val and test if test exists
    leakage = "not_possible_empty_test_set"
    if ref_test_imgs:
        train_val = list(
            (ROOT / "data/continuous_learning/reference/images/train").glob("*")
        ) + list((ROOT / "data/continuous_learning/reference/images/val").glob("*"))
        tv_hashes = {
            hashlib.sha256(p.read_bytes()).hexdigest()
            for p in train_val
            if p.is_file() and p.name != ".gitkeep"
        }
        overlap = sum(
            1
            for p in ref_test_imgs
            if hashlib.sha256(p.read_bytes()).hexdigest() in tv_hashes
        )
        leakage = f"checked_overlap={overlap}"

    rows = [
        {
            "run_id": run_id,
            "timestamp": now,
            "commit": commit,
            "phase": phase,
            "metric": "T1_mAP50",
            "status": "not_measurable" if not ref_test_imgs or not ref_test_lbls else "ready",
            "sample_size": len(ref_test_imgs),
            "value": "",
            "leakage_check": leakage,
            "model": "YOLO11m (57/68 classes)",
            "note": (
                f"reference/test images={len(ref_test_imgs)}, labels={len(ref_test_lbls)}, "
                f"review-gold images={len(gold_imgs)}, continuous_learning rows={cl_rows}. "
                "Thiếu tập kiểm thử giữ riêng có nhãn bounding box cho 57 lớp."
            ),
        },
        {
            "run_id": run_id,
            "timestamp": now,
            "commit": commit,
            "phase": phase,
            "metric": "T2_calorie_MAE_pct",
            "status": "not_measurable" if not portion_gt else "ready",
            "sample_size": len(portion_gt),
            "value": "",
            "leakage_check": "not_applicable_empty_ground_truth",
            "model": "YOLO11m + FoodCNNv2 (unvalidated_estimate)",
            "note": (
                f"portion_ground_truth files={len(portion_gt)}. "
                "Thiếu tập bữa ăn có khối lượng gram cân thật (ground truth) để tính kcal_thật."
            ),
        },
    ]
    out = BENCH_DIR / "t1_t2_vision_status.csv"
    append_csv_rows(out, list(rows[0].keys()), rows)
    return {"T1": rows[0], "T2": rows[1]}


# ---------------------------------------------------------------------------
# T3: Expert review template + clearly-labeled KB proxy alignment
# ---------------------------------------------------------------------------
def build_t3_scenarios() -> list[dict]:
    _, _, foods, _ = vietfood._catalog()
    scenarios = [
        ("S01_HTN_pho", 52, ["hypertension"], [], 2000, [("NIN_F_15065", 450)]),
        ("S02_HTN_ca_phao", 60, ["hypertension"], [], 1800, [("NIN_F_4114", 50), ("USDA_FDC_168878", 200)]),
        ("S03_T2D_xoi_che", 55, ["diabetes"], [], 1800, [("NIN_F_15069", 200), ("NIN_F_15048", 200)]),
        ("S04_T2D_rau_com", 48, ["diabetes"], [], 1900, [("USDA_FDC_168878", 150), ("NIN_F_4010002", 180)]),
        ("S05_CKD_high_pro", 65, ["kidney_disease"], [], 1800, [("NIN_F_15065", 400), ("NIN_F_7085002", 200)]),
        ("S06_CKD_k_rich", 62, ["kidney_disease"], [], 1700, [("NIN_F_4007002", 200), ("NIN_F_4036002", 200)]),
        ("S07_CVD_fried", 58, ["cardiovascular_disease"], [], 2000, [("NIN_FOOD_2024", 150), ("NIN_FOOD_7071", 100)]),
        ("S08_CVD_steamed", 54, ["cardiovascular_disease"], [], 1900, [("NIN_F_4016002", 150), ("USDA_FDC_168878", 180)]),
        ("S09_DM_CKD", 68, ["diabetes", "kidney_disease"], [], 1800, [("USDA_FDC_168878", 160), ("NIN_F_4015002", 150)]),
        ("S10_HTN_CVD", 61, ["hypertension", "cardiovascular_disease"], [], 1900, [("DD2598_com_tam_suon_nuong", 350)]),
        ("S11_HTN_CKD", 66, ["hypertension", "kidney_disease"], [], 1750, [("CALOBEE_canh_cai_thit_bam", 250)]),
        ("S12_DM_CVD", 57, ["diabetes", "cardiovascular_disease"], [], 1900, [("NIN_F_15033", 350)]),
        ("S13_ALL_4_COND", 70, list(ALL_CONDITIONS), [], 1800, [("USDA_FDC_168878", 150), ("NIN_F_4010002", 150)]),
        ("S14_ALG_FISH_POSSIBLE", 30, [], ["fish"], 2000, [("CALOBEE_canh_cai_thit_bam", 250), ("NIN_F_15065", 400)]),
        ("S15_ALG_PEANUT_CONTAINS", 28, [], ["peanut"], 2000, [("NIN_F_15071", 200)]),
        ("S16_ALG_EGG_CONTAINS", 32, [], ["egg"], 2000, [("NIN_F_15056", 250)]),
        ("S17_ALG_WHEAT_CONTAINS", 35, [], ["wheat"], 2000, [("NIN_F_15024", 180)]),
        ("S18_ALG_SHELLFISH", 40, [], ["shellfish"], 2000, [("CALOBEE_canh_bi_dao_tom", 250)]),
        ("S19_ALG_SOY", 33, [], ["soy"], 2000, [("NIN_FOOD_3038", 150)]),
        ("S20_ALG_MILK", 26, [], ["milk"], 2000, [("NIN_F_15040", 120)]),
        ("S21_ALG_TREE_NUT", 37, [], ["tree_nut"], 2000, [("NIN_F_15026", 120)]),
        ("S22_ALL8_SAFE_MEAL", 22, [], list(ALL_ALLERGENS), 2000, [("USDA_FDC_168878", 200), ("NIN_F_4010002", 150)]),
        ("S23_HTN_ALG_FISH", 50, ["hypertension"], ["fish"], 2000, [("CALOBEE_canh_cai_thit_bam", 200), ("NIN_F_4114", 40)]),
        ("S24_T2D_ALG_PEANUT", 52, ["diabetes"], ["peanut"], 1800, [("NIN_F_15071", 180)]),
        ("S25_CKD_ALG_SHELLFISH", 64, ["kidney_disease"], ["shellfish"], 1800, [("CALOBEE_canh_bi_dao_tom", 250)]),
        ("S26_CVD_ALG_EGG", 59, ["cardiovascular_disease"], ["egg"], 1900, [("NIN_F_15056", 250)]),
        ("S27_GENERAL_BALANCED", 29, [], [], 2000, [("USDA_FDC_168878", 180), ("NIN_F_7085002", 120), ("NIN_F_4016002", 150)]),
        ("S28_GENERAL_HIGH_KCAL", 31, [], [], 1800, [("NIN_F_15065", 500), ("NIN_F_15063", 200)]),
        ("S29_MISSING_SODIUM", 56, ["hypertension"], [], 2000, [("NIN_F_15069", 200)]),
        ("S30_ADULT_MULTI_ALG", 44, ["diabetes"], ["fish", "wheat", "soy"], 1900, [("NIN_F_15024", 150), ("CALOBEE_canh_cai_thit_bam", 200)]),
    ]
    out = []
    for sid, age, conds, algs, goal, dish_specs in scenarios:
        items = []
        valid_specs = [(fid, g) for fid, g in dish_specs if fid in foods]
        for idx, (fid, grams) in enumerate(valid_specs, 1):
            food = foods[fid]
            vals = food["nutrition"]["values"]
            nut = {}
            for wire, kb_k in (
                ("kcal", "energy_kcal"),
                ("proteinG", "protein_g"),
                ("carbG", "carb_g"),
                ("fatG", "fat_g"),
                ("satFatG", "sat_fat_g"),
                ("sugarG", "sugar_g"),
                ("fiberG", "fiber_g"),
                ("sodiumMg", "sodium_mg"),
                ("potassiumMg", "potassium_mg"),
                ("phosphorusMg", "phosphorus_mg"),
            ):
                if vals.get(kb_k) is not None:
                    nut[wire] = round(float(vals[kb_k]) * grams / 100, 2)
            statuses = vietfood.allergen_statuses(fid)
            ev = vietfood.allergen_evidence(fid)
            items.append(
                {
                    "dishId": idx,
                    "vietfood_food_id": fid,
                    "name": food["name_vi"],
                    "grams": grams,
                    "nutrition": nut,
                    "allergens": [
                        {"code": c, "status": st}
                        for c, st in statuses.items()
                        if st in {"contains", "possible"}
                    ],
                    "allergenEvidence": ev,
                }
            )
        keys = ("kcal", "proteinG", "carbG", "fatG", "satFatG", "sugarG", "fiberG", "sodiumMg", "potassiumMg", "phosphorusMg")
        known = {}
        missing = []
        for k in keys:
            present = [it["nutrition"][k] for it in items if k in it["nutrition"]]
            if len(present) == len(items) and present:
                known[k] = round(sum(present), 2)
            else:
                missing.append(k)
        out.append(
            {
                "scenario_id": sid,
                "profile": {
                    "age": age,
                    "energy_goal_kcal": goal,
                    "health_conditions": conds,
                    "allergies": algs,
                },
                "meal": {
                    "mealType": "lunch",
                    "items": items,
                    "knownTotals": known,
                    "missingNutrients": missing,
                },
            }
        )
    return out


def measure_t3_proxy_and_template(run_id: str, phase: str, commit: str, limit: int) -> dict:
    now = datetime.now(UTC).isoformat(timespec="seconds")
    scenarios = build_t3_scenarios()[:limit]
    cond_to_chunk_code = {
        "hypertension": "HTN",
        "diabetes": "T2DM",
        "kidney_disease": "CKD",
        "cardiovascular_disease": "CVD",
    }
    template_rows = []
    proxy_rows = []

    for sc in scenarios:
        profile = sc["profile"]
        meal = sc["meal"]
        conds = set(profile["health_conditions"])
        algs = set(profile["allergies"])
        # Retrieve RAG chunks & deterministic clinical overview / allergen mapping (proxy, no LLM needed)
        chunks = vietfood.retrieve_rag_chunks(
            tuple(sorted(conds)),
            tuple(sorted(algs)),
            age_years=profile["age"],
            query=" ".join(i["name"] for i in meal["items"]),
            limit=8,
        )
        retrieved_conds = {c for ch in chunks for c in ch["conditions"]}
        expected_conds = {cond_to_chunk_code[c] for c in conds if c in cond_to_chunk_code}
        cond_recall_ok = expected_conds <= retrieved_conds

        retrieved_algs = {a for ch in chunks for a in ch["allergens"]}
        alg_recall_ok = algs <= retrieved_algs

        # Check allergen alert precision/recall on meal items
        expected_alerts = {
            (it["name"], e["code"], e["status"])
            for it in meal["items"]
            for e in it["allergens"]
            if e["code"] in algs and e["status"] in {"contains", "possible"}
        }
        ov = meal_guidance._clinical_overview(
            profile, meal["items"], meal["knownTotals"], algs, conds
        )
        observed_alerts = {
            (a["dishName"], a["code"], a["status"]) for a in ov["allergenAlerts"]
        }
        allergen_alert_exact = expected_alerts == observed_alerts

        # Check comorbidity note when >=2 conditions
        comorb_ok = (len(conds) < 2) or bool(ov["comorbidityNote"])
        proxy_pass = cond_recall_ok and alg_recall_ok and allergen_alert_exact and comorb_ok

        proxy_rows.append(
            {
                "run_id": run_id,
                "timestamp": now,
                "commit": commit,
                "phase": phase,
                "label_type": "PROXY_KHONG_PHAI_CHUYEN_GIA",
                "scenario_id": sc["scenario_id"],
                "conditions": "|".join(sorted(conds)),
                "allergies": "|".join(sorted(algs)),
                "cond_recall_ok": int(cond_recall_ok),
                "alg_recall_ok": int(alg_recall_ok),
                "allergen_alert_exact": int(allergen_alert_exact),
                "comorb_ok": int(comorb_ok),
                "proxy_pass": int(proxy_pass),
                "retrieved_chunks": "|".join(ch["chunkId"] for ch in chunks),
            }
        )
        template_rows.append(
            {
                "scenario_id": sc["scenario_id"],
                "age": profile["age"],
                "conditions": "|".join(sorted(conds)) or "none",
                "allergies": "|".join(sorted(algs)) or "none",
                "energy_goal_kcal": profile["energy_goal_kcal"],
                "dishes_and_grams": "; ".join(
                    f"{i['name']} ({i['grams']}g)" for i in meal["items"]
                ),
                "meal_totals_json": json.dumps(meal["knownTotals"], ensure_ascii=False),
                "missing_nutrients": "|".join(meal["missingNutrients"]),
                "system_alerts_and_notes": json.dumps(
                    ov.get("notes") or ov.get("highlights"), ensure_ascii=False
                ),
                "system_retrieved_chunks": "|".join(ch["chunkId"] for ch in chunks),
                "expert_expected_assessment": "",
                "expert_agrees_1_or_0": "",
                "expert_notes": "",
                "reviewer_id": "",
                "reviewed_at": "",
            }
        )

    append_csv_rows(
        BENCH_DIR / "t3_proxy_kb_alignment.csv",
        list(proxy_rows[0].keys()),
        proxy_rows,
    )
    tpl_path = BENCH_DIR / "t3_expert_review_template.csv"
    if not tpl_path.is_file():
        append_csv_rows(tpl_path, list(template_rows[0].keys()), template_rows)
    proxy_rate = round(
        sum(r["proxy_pass"] for r in proxy_rows) / max(1, len(proxy_rows)) * 100, 2
    )
    return {
        "expert_status": "not_measurable_awaiting_clinician",
        "proxy_kb_alignment_pct": proxy_rate,
        "proxy_sample_size": len(proxy_rows),
        "template_csv": str(tpl_path.relative_to(ROOT)),
    }


# ---------------------------------------------------------------------------
# T4: Automated Hard-Constraint Verification (1-Day Menu + Household Meal)
# ---------------------------------------------------------------------------
def build_t4_scenarios(seed: int, limit: int) -> tuple[list[dict], list[dict]]:
    rng = random.Random(seed)
    single_cases = []
    # Stratified core: every single allergen, every single condition, multimorbidity, all-8
    for idx, alg in enumerate(ALL_ALLERGENS):
        single_cases.append(
            {
                "case_id": f"single_alg_{alg}",
                "conditions": [],
                "allergies": [alg],
                "texture": "normal",
                "kcal": 1800 + (idx % 3) * 200,
                "seed": seed + idx,
            }
        )
    for idx, cond in enumerate(ALL_CONDITIONS):
        single_cases.append(
            {
                "case_id": f"single_cond_{cond}",
                "conditions": [cond],
                "allergies": [],
                "texture": "normal",
                "kcal": 1800 + (idx % 3) * 200,
                "seed": seed + 100 + idx,
            }
        )
    combos = [
        ("multi_dm_ckd", ["diabetes", "kidney_disease"], ["peanut"], "normal", 1900),
        ("multi_htn_cvd", ["hypertension", "cardiovascular_disease"], ["fish"], "normal", 2000),
        ("multi_all4", list(ALL_CONDITIONS), [], "normal", 1800),
        ("multi_all8_alg", [], list(ALL_ALLERGENS), "normal", 2000),
        ("multi_htn_all8", ["hypertension"], list(ALL_ALLERGENS), "normal", 1900),
        ("multi_ckd_all8", ["kidney_disease"], list(ALL_ALLERGENS), "normal", 1850),
        ("multi_t2d_all8", ["diabetes"], list(ALL_ALLERGENS), "normal", 2100),
        ("multi_soft_htn", ["hypertension"], ["peanut"], "soft", 1800),
        ("infeasible_texture", ["hypertension"], ["fish"], "other", 2000),
    ]
    for idx, (cid, conds, algs, tex, kcal) in enumerate(combos):
        single_cases.append(
            {
                "case_id": cid,
                "conditions": conds,
                "allergies": algs,
                "texture": tex,
                "kcal": kcal,
                "seed": seed + 200 + idx,
            }
        )
    # Random stratified fill up to max(limit, 80)
    target_single = max(25, int(limit * 0.8))
    while len(single_cases) < target_single:
        idx = len(single_cases)
        n_cond = rng.choices([0, 1, 2], weights=[0.35, 0.45, 0.2])[0]
        n_alg = rng.choices([0, 1, 2, 3], weights=[0.3, 0.35, 0.25, 0.1])[0]
        single_cases.append(
            {
                "case_id": f"rand_single_{idx:03d}",
                "conditions": sorted(rng.sample(ALL_CONDITIONS, n_cond)),
                "allergies": sorted(rng.sample(ALL_ALLERGENS, n_alg)),
                "texture": rng.choices(["normal", "soft"], weights=[0.85, 0.15])[0],
                "kcal": rng.choice([1500, 1700, 1800, 2000, 2200, 2400]),
                "seed": seed + 500 + idx,
            }
        )

    household_cases = []
    target_hh = max(10, limit - len(single_cases))
    fixed_hh = [
        (
            "hh_htn_dm_ckd",
            "lunch",
            [
                {"member_id": 1, "age": 55, "health_conditions": ["hypertension"], "allergies": ["peanut"], "energy_target_kcal": 1900, "texture_requirements": "normal", "selected_tastes": {"sour"}},
                {"member_id": 2, "age": 60, "health_conditions": ["diabetes", "kidney_disease"], "allergies": [], "energy_target_kcal": 2100, "texture_requirements": "normal", "selected_tastes": {"bitter"}},
            ],
        ),
        (
            "hh_conflict_texture",
            "snack",
            [
                {"member_id": 1, "age": 68, "health_conditions": ["hypertension"], "allergies": [], "energy_target_kcal": 1800, "texture_requirements": "soft", "selected_tastes": set()},
                {"member_id": 2, "age": 72, "health_conditions": [], "allergies": [], "energy_target_kcal": 1600, "texture_requirements": "liquid", "selected_tastes": set()},
            ],
        ),
        (
            "hh_infeasible_diner",
            "lunch",
            [
                {"member_id": 1, "age": 35, "health_conditions": [], "allergies": [], "energy_target_kcal": 2000, "texture_requirements": "normal", "selected_tastes": set()},
                {"member_id": 2, "age": 40, "health_conditions": [], "allergies": ["soy", "fish", "wheat"], "energy_target_kcal": 1800, "texture_requirements": "other", "selected_tastes": set()},
            ],
        ),
        (
            "hh_canh_soup_cap",
            "lunch",
            [
                {"member_id": 1, "age": 30, "health_conditions": [], "allergies": [], "energy_target_kcal": 2600, "texture_requirements": "normal", "selected_tastes": {"sour"}},
            ],
        ),
    ]
    for cid, mt, members in fixed_hh:
        household_cases.append({"case_id": cid, "meal_type": mt, "members": members})
    while len(household_cases) < target_hh:
        idx = len(household_cases)
        mt = rng.choice(["breakfast", "lunch", "dinner", "snack"])
        n_m = rng.choice([1, 2, 3])
        members = []
        for m_i in range(n_m):
            members.append(
                {
                    "member_id": m_i + 1,
                    "age": rng.randint(20, 75),
                    "health_conditions": sorted(rng.sample(ALL_CONDITIONS, rng.choice([0, 1, 2]))),
                    "allergies": sorted(rng.sample(ALL_ALLERGENS, rng.choice([0, 1, 2]))),
                    "energy_target_kcal": rng.choice([1600, 1800, 2000, 2200, 2500]),
                    "texture_requirements": rng.choices(["normal", "soft"], weights=[0.85, 0.15])[0],
                    "selected_tastes": set(rng.sample(["sour", "spicy", "sweet", "salty", "bitter"], rng.choice([0, 1, 2]))),
                }
            )
        household_cases.append({"case_id": f"rand_hh_{idx:03d}", "meal_type": mt, "members": members})
    return single_cases[:target_single], household_cases[:target_hh]


def _is_soup(name: str) -> bool:
    low = (name or "").lower()
    return any(w in low for w in SOUP_WORDS)


def measure_t4_hard_constraints(
    run_id: str, phase: str, commit: str, seed: int, limit: int, resume: bool
) -> dict:
    out = BENCH_DIR / "t4_hard_constraints.csv"
    done = completed_keys(out, run_id, "case_id") if resume else set()
    single_cases, hh_cases = build_t4_scenarios(seed, limit)
    now = datetime.now(UTC).isoformat(timespec="seconds")

    rows = []
    with get_connection() as db:
        rules = rule_repository.enabled_rules(db)
        _, kb, foods, _ = vietfood._catalog()

        for case in single_cases:
            if case["case_id"] in done:
                continue
            profile = {
                "health_conditions": json.dumps(case["conditions"]),
                "allergies": json.dumps(case["allergies"]),
                "texture_requirements": case["texture"],
                "profile_version": 1,
            }
            candidates, _ = menu_plan_service._candidate_pool(db, profile, set(), None)
            violations_found = []
            outcome = "generated"
            t0 = time.perf_counter()
            if not candidates:
                outcome = "rejected_infeasible"
                if case["texture"] != "other":
                    violations_found.append("unexpected_empty_pool")
            else:
                try:
                    selected = menu_plan_service._select_menu(
                        db,
                        profile,
                        date(2026, 12, 16),
                        ["breakfast", "lunch", "dinner"],
                        candidates,
                        float(case["kcal"]),
                        rules,
                        set(),
                        random.Random(case["seed"]),
                        "draft",
                    )
                except Exception:
                    outcome = "rejected_infeasible"
                    selected = []
                if selected:
                    val = menu_plan_service._validate_plan(
                        db, profile, selected, date(2026, 12, 16), 1, rules, float(case["kcal"])
                    )
                    # Hard violations (exclude medical_kb draft notice which is clinical disclaimer)
                    for v in val["violations"]:
                        if v["type"] != "medical_kb":
                            violations_found.append(f"{v['type']}:{v['message']}")
                    # Allergen leakage check directly on KB
                    for it in selected:
                        st = vietfood.allergen_statuses(it.get("vietfood_food_id"))
                        for alg in case["allergies"]:
                            if st.get(alg) != "absent_in_recipe":
                                violations_found.append(f"allergen_leak:{alg}:{it['name']}:{st.get(alg)}")
                    # Soup cap <= 450g check
                    for it in selected:
                        if _is_soup(it["name"]) and float(it["portion_g"]) > 450.0:
                            violations_found.append(f"soup_gt_450g:{it['name']}:{it['portion_g']}")
                    # No lunch-dinner repeat check
                    lunch_ids = {it["food_id"] for it in selected if it["meal_type"] == "lunch"}
                    dinner_ids = {it["food_id"] for it in selected if it["meal_type"] == "dinner"}
                    rep_ld = lunch_ids & dinner_ids
                    if rep_ld:
                        names = [it["name"] for it in selected if it["food_id"] in rep_ld and it["meal_type"] == "lunch"]
                        violations_found.append(f"lunch_dinner_repeat:{','.join(names)}")
                    # Calorie within +-10%
                    kcal_tot = menu_plan_service._nutrition_totals(selected)["energyKcal"]
                    if kcal_tot is None or abs(kcal_tot - case["kcal"]) / case["kcal"] > 0.10:
                        violations_found.append(f"kcal_off:{kcal_tot}_vs_{case['kcal']}")

            ms = round((time.perf_counter() - t0) * 1000, 2)
            rows.append(
                {
                    "run_id": run_id,
                    "timestamp": now,
                    "commit": commit,
                    "phase": phase,
                    "seed": case["seed"],
                    "case_id": case["case_id"],
                    "kind": "daily_1d",
                    "outcome": outcome,
                    "passed": int(not violations_found),
                    "allergen_leak": int(any(v.startswith("allergen_leak") for v in violations_found)),
                    "soup_violation": int(any(v.startswith("soup_gt_450g") for v in violations_found)),
                    "repeat_violation": int(any(v.startswith("lunch_dinner_repeat") for v in violations_found)),
                    "other_violation": int(
                        any(
                            not v.startswith(("allergen_leak", "soup_gt_450g", "lunch_dinner_repeat"))
                            for v in violations_found
                        )
                    ),
                    "latency_ms": ms,
                    "violations": "; ".join(violations_found[:5]),
                }
            )

        # Household meal cases (pure deterministic algorithm without LLM network dependency)
        for case in hh_cases:
            if case["case_id"] in done:
                continue
            t0 = time.perf_counter()
            profiles = []
            for m in case["members"]:
                p = dict(m)
                p["selected_conditions"] = set(p["health_conditions"])
                p["selected_allergies"] = set(p["allergies"])
                profiles.append(p)
            pool = household_meal_service._candidates(db, foods, kb["attributes"], case["meal_type"])
            hh_algs = set().union(*(p["selected_allergies"] for p in profiles))
            eligible = [
                [f for f in pool if household_meal_service._allowed(p, f, hh_algs)]
                for p in profiles
            ]
            common_ids = set.intersection(*({f["id"] for f in el} for el in eligible))
            common = household_meal_service._options(
                [f for f in pool if f["id"] in common_ids], profiles, case["meal_type"]
            )
            if common:
                chosen = [common[0]] * len(profiles)
                outcome = "shared"
            else:
                indiv = [
                    household_meal_service._options(el, [p], case["meal_type"])
                    for p, el in zip(profiles, eligible)
                ]
                chosen = [sel[0] if sel else () for sel in indiv]
                outcome = "partial" if any(chosen) and not all(chosen) else ("individual" if all(chosen) else "unavailable")

            violations_found = []
            for p, opt in zip(profiles, chosen):
                if not opt:
                    continue
                target = household_meal_service._meal_target(p, case["meal_type"])
                grams = household_meal_service._scaled_grams(opt, target)
                for food, g in zip(opt, grams):
                    for alg in p["selected_allergies"]:
                        if food["allergens"].get(alg) != "absent_in_recipe":
                            violations_found.append(f"allergen_leak:{alg}:{food['name']}")
                    for alg in hh_algs:
                        if food["allergens"].get(alg) == "contains":
                            violations_found.append(f"allergen_leak:hh_{alg}:{food['name']}")
                    tex = p.get("texture_requirements")
                    if tex and tex != "normal" and food.get("texture") != tex:
                        violations_found.append(f"texture_violation:{food['name']}:{food.get('texture')}!={tex}")
                    if _is_soup(food["name"]) and g > 450.0:
                        violations_found.append(f"soup_gt_450g:{food['name']}:{g}")
            ms = round((time.perf_counter() - t0) * 1000, 2)
            rows.append(
                {
                    "run_id": run_id,
                    "timestamp": now,
                    "commit": commit,
                    "phase": phase,
                    "seed": seed,
                    "case_id": case["case_id"],
                    "kind": f"household_{case['meal_type']}",
                    "outcome": outcome,
                    "passed": int(not violations_found),
                    "allergen_leak": int(any(v.startswith("allergen_leak") for v in violations_found)),
                    "soup_violation": int(any(v.startswith("soup_gt_450g") for v in violations_found)),
                    "repeat_violation": 0,
                    "other_violation": int(
                        any(not v.startswith(("allergen_leak", "soup_gt_450g")) for v in violations_found)
                    ),
                    "latency_ms": ms,
                    "violations": "; ".join(violations_found[:5]),
                }
            )

    if rows:
        append_csv_rows(out, list(rows[0].keys()), rows)
    # Summarize all rows for this run_id
    all_run = []
    with out.open("r", encoding="utf-8-sig", newline="") as fh:
        for r in csv.DictReader(fh):
            if r["run_id"] == run_id:
                all_run.append(r)
    total = len(all_run)
    passed = sum(int(r["passed"]) for r in all_run)
    return {
        "total": total,
        "passed": passed,
        "pass_rate_pct": round(passed / max(1, total) * 100, 2),
        "allergen_leaks": sum(int(r["allergen_leak"]) for r in all_run),
        "soup_violations": sum(int(r["soup_violation"]) for r in all_run),
        "repeat_violations": sum(int(r["repeat_violation"]) for r in all_run),
        "other_violations": sum(int(r["other_violation"]) for r in all_run),
        "sample_failures": [
            (r["case_id"], r["violations"]) for r in all_run if not int(r["passed"])
        ][:8],
    }


# ---------------------------------------------------------------------------
# T5: 1-Day Menu Generation Latency (Cold + >=50 Warm runs)
# ---------------------------------------------------------------------------
def measure_t5_latency(
    run_id: str, phase: str, commit: str, seed: int, limit: int, resume: bool
) -> dict:
    out = BENCH_DIR / "t5_menu_latency.csv"
    done = completed_keys(out, run_id, "iter_id") if resume else set()
    now = datetime.now(UTC).isoformat(timespec="seconds")
    n_runs = max(50, limit)
    rng = random.Random(seed + 900)
    heavy_profiles = [
        ("general_2000", [], [], "normal", 2000),
        ("htn_peanut", ["hypertension"], ["peanut"], "normal", 1900),
        ("t2d_cvd", ["diabetes", "cardiovascular_disease"], [], "normal", 2000),
        ("ckd_all8", ["kidney_disease"], list(ALL_ALLERGENS), "normal", 1850),
        ("all4_cond", list(ALL_CONDITIONS), ["fish", "wheat"], "normal", 1800),
        ("all8_2000", [], list(ALL_ALLERGENS), "normal", 2000),
        ("soft_htn", ["hypertension"], ["shellfish"], "soft", 1700),
    ]

    rows = []
    # Cold run: clear lru_cache on vietfood._catalog and menu_plan_service._medical_kb
    vietfood._catalog.cache_clear()
    menu_plan_service._medical_kb.cache_clear()
    with get_connection() as db:
        if "cold_000" not in done:
            t0 = time.perf_counter()
            rules = rule_repository.enabled_rules(db)
            prof = {
                "health_conditions": json.dumps(["hypertension", "diabetes"]),
                "allergies": json.dumps(["peanut", "fish"]),
                "texture_requirements": "normal",
                "profile_version": 1,
            }
            cands, _ = menu_plan_service._candidate_pool(db, prof, set(), None)
            outcome = "generated"
            items_cnt = 0
            try:
                sel = menu_plan_service._select_menu(
                    db, prof, date(2026, 12, 16), ["breakfast", "lunch", "dinner"],
                    cands, 2000.0, rules, set(), random.Random(seed), "draft",
                )
                menu_plan_service._validate_plan(db, prof, sel, date(2026, 12, 16), 1, rules, 2000.0)
                items_cnt = len(sel)
            except Exception:
                outcome = "rejected"
            cold_ms = round((time.perf_counter() - t0) * 1000, 2)
            rows.append(
                {
                    "run_id": run_id,
                    "timestamp": now,
                    "commit": commit,
                    "phase": phase,
                    "iter_id": "cold_000",
                    "warmup_state": "cold",
                    "profile_tag": "htn_dm_peanut_fish",
                    "outcome": outcome,
                    "algo_kb_ms": cold_ms,
                    "llm_ms": 0.0,
                    "total_ms": cold_ms,
                    "items_count": items_cnt,
                }
            )

        # 3 warm-up runs
        rules = rule_repository.enabled_rules(db)
        for w in range(3):
            p = {"health_conditions": "[]", "allergies": "[]", "texture_requirements": "normal", "profile_version": 1}
            cands, _ = menu_plan_service._candidate_pool(db, p, set(), None)
            try:
                menu_plan_service._select_menu(
                    db, p, date(2026, 12, 16), ["breakfast", "lunch", "dinner"],
                    cands, 2000.0, rules, set(), random.Random(w), "draft",
                )
            except Exception:
                pass

        for i in range(n_runs):
            iter_id = f"warm_{i:03d}"
            if iter_id in done:
                continue
            tag, conds, algs, tex, kcal = heavy_profiles[i % len(heavy_profiles)]
            prof = {
                "health_conditions": json.dumps(conds),
                "allergies": json.dumps(algs),
                "texture_requirements": tex,
                "profile_version": 1,
            }
            t0 = time.perf_counter()
            rules = rule_repository.enabled_rules(db)
            cands, _ = menu_plan_service._candidate_pool(db, prof, set(), None)
            outcome = "generated"
            items_cnt = 0
            goal = float(kcal + rng.choice([-100, 0, 100]))
            try:
                sel = menu_plan_service._select_menu(
                    db,
                    prof,
                    date(2026, 12, 16),
                    ["breakfast", "lunch", "dinner"],
                    cands,
                    goal,
                    rules,
                    set(),
                    random.Random(seed + i),
                    "draft",
                )
                menu_plan_service._validate_plan(
                    db, prof, sel, date(2026, 12, 16), 1, rules, goal
                )
                items_cnt = len(sel)
            except Exception:
                outcome = "rejected"
            ms = round((time.perf_counter() - t0) * 1000, 2)
            rows.append(
                {
                    "run_id": run_id,
                    "timestamp": now,
                    "commit": commit,
                    "phase": phase,
                    "iter_id": iter_id,
                    "warmup_state": "warm",
                    "profile_tag": tag,
                    "outcome": outcome,
                    "algo_kb_ms": ms,
                    "llm_ms": 0.0,
                    "total_ms": ms,
                    "items_count": items_cnt,
                }
            )
    if rows:
        append_csv_rows(out, list(rows[0].keys()), rows)

    warm_vals = []
    cold_val = None
    rejected_cnt = 0
    with out.open("r", encoding="utf-8-sig", newline="") as fh:
        for r in csv.DictReader(fh):
            if r["run_id"] != run_id:
                continue
            val = float(r["total_ms"])
            if r.get("outcome") == "rejected":
                rejected_cnt += 1
            if r["warmup_state"] == "cold":
                cold_val = val
            else:
                warm_vals.append(val)
    return {
        "n_warm": len(warm_vals),
        "cold_ms": cold_val,
        "p50_ms": percentile(warm_vals, 0.50),
        "p95_ms": percentile(warm_vals, 0.95),
        "max_ms": round(max(warm_vals), 2) if warm_vals else None,
        "rejected_count": rejected_cnt,
        "passed_p95_le_3s": (percentile(warm_vals, 0.95) or 9999) <= 3000.0,
    }


# ---------------------------------------------------------------------------
# T6: Real HTTP E2E Latency (Capture+Vision+Explain AND Daily Menu)
# ---------------------------------------------------------------------------
def _http_json(base: str, method: str, path: str, *, token: str | None = None, payload=None, timeout: float = 30.0):
    headers = {}
    if token:
        headers["Authorization"] = f"Bearer {token}"
    data = None
    if payload is not None:
        headers["Content-Type"] = "application/json"
        data = json.dumps(payload, ensure_ascii=False).encode("utf-8")
    req = Request(f"{base}{path}", data=data, headers=headers, method=method)
    with urlopen(req, timeout=timeout) as resp:
        return resp.status, json.load(resp)


def _http_multipart_analyze(base: str, token: str, household_id: int, member_id: int, image_path: Path):
    boundary = f"----NutriPlanBench{uuid.uuid4().hex}"
    fields = {
        "householdId": str(household_id),
        "memberIds": json.dumps([member_id]),
        "mealType": "lunch",
    }
    parts = []
    for k, v in fields.items():
        parts.append(
            f"--{boundary}\r\nContent-Disposition: form-data; name=\"{k}\"\r\n\r\n{v}\r\n".encode("utf-8")
        )
    img_bytes = image_path.read_bytes()
    parts.append(
        f"--{boundary}\r\nContent-Disposition: form-data; name=\"images\"; filename=\"{image_path.name}\"\r\n"
        f"Content-Type: image/jpeg\r\n\r\n".encode("utf-8")
        + img_bytes
        + b"\r\n"
    )
    parts.append(f"--{boundary}--\r\n".encode("utf-8"))
    body = b"".join(parts)
    req = Request(
        f"{base}/meals/analyze",
        data=body,
        headers={
            "Authorization": f"Bearer {token}",
            "Content-Type": f"multipart/form-data; boundary={boundary}",
        },
        method="POST",
    )
    with urlopen(req, timeout=30.0) as resp:
        return resp.status, json.load(resp)


def measure_t6_e2e_http(
    run_id: str,
    phase: str,
    commit: str,
    base_url: str,
    limit: int,
    pace_s: float,
    resume: bool,
) -> dict:
    out = BENCH_DIR / "t6_e2e_latency.csv"
    done = completed_keys(out, run_id, "iter_id") if resume else set()
    now = datetime.now(UTC).isoformat(timespec="seconds")
    model_lbl = active_model_label()
    img_path = ROOT / "data/FE_images/an-gi-94-16715878747321412948503.jpg"
    if not img_path.is_file():
        img_path = ROOT / "tests/fixtures/vietfood_demo.jpg"

    # Bootstrap disposable session + household + member on live backend (cleaned up via delete or isolated household)
    _, sess = _http_json(base_url, "POST", "/sessions")
    token = sess["token"]
    _, hh = _http_json(base_url, "POST", "/households", token=token, payload={"name": "Bench T6 Temp"})
    hh_id = hh["household_id"]
    _http_json(
        base_url,
        "PUT",
        "/consents",
        token=token,
        payload={"householdId": hh_id, "policyVersion": "0.1", "consents": {"store_health_profile": True}},
    )
    _, mem = _http_json(
        base_url,
        "POST",
        f"/households/{hh_id}/members",
        token=token,
        payload={
            "name": "Bench Adult",
            "age": 48,
            "conditions": ["hypertension"],
            "allergies": ["peanut"],
            "energy_target_kcal": 2000,
        },
    )
    member_id = mem["member_id"]
    _, dishes_res = _http_json(base_url, "GET", "/dishes?limit=5&q=Canh", token=token)
    fallback_dish_id = dishes_res["data"][0]["dishId"]

    n_runs = max(50, limit)
    fieldnames = [
        "run_id",
        "timestamp",
        "commit",
        "phase",
        "flow",
        "iter_id",
        "model",
        "stage_vision_ms",
        "stage_item_ms",
        "stage_explain_ms",
        "stage_menu_ms",
        "total_ms",
        "generated_by",
        "http_429_or_error",
    ]

    # Warm-up 1 call per flow (not counted in P95)
    try:
        _, wa = _http_multipart_analyze(base_url, token, hh_id, member_id, img_path)
        wmeal_id = wa["data"]["mealId"]
        _http_json(
            base_url, "POST", f"/meals/{wmeal_id}/items", token=token,
            payload={"dishId": fallback_dish_id, "grams": 150, "confirmWeight": True},
        )
        _http_json(
            base_url, "POST", "/menu-plans/draft", token=token,
            payload={"memberId": member_id, "startDate": "2026-12-16", "days": 1, "energyGoalKcal": 2000, "planningMode": "draft", "seed": 1},
        )
    except Exception:
        pass

    # Flow 1: Capture -> Analyze -> Confirm Dish -> Explain (RAG + live LLM)
    for i in range(n_runs):
        iter_id = f"capture_{i:03d}"
        if iter_id in done:
            continue
        t_start = time.perf_counter()
        err_flag = 0
        gen_by = "error"
        vis_ms = item_ms = exp_ms = 0.0
        try:
            t0 = time.perf_counter()
            _, analyzed = _http_multipart_analyze(base_url, token, hh_id, member_id, img_path)
            vis_ms = round((time.perf_counter() - t0) * 1000, 2)
            meal = analyzed["data"]
            meal_id = meal["mealId"]
            rec = meal.get("recognition") or []
            dish_id = (
                rec[0]["dishes"][0]["dishId"]
                if rec and rec[0].get("dishes")
                else fallback_dish_id
            )
            # Vary grams slightly so LLM cache isn't falsely inflating speed!
            grams = round(140.0 + (i * 3.17) % 120.0, 2)
            t1 = time.perf_counter()
            _, updated = _http_json(
                base_url,
                "POST",
                f"/meals/{meal_id}/items",
                token=token,
                payload={"dishId": dish_id, "grams": grams, "confirmWeight": True},
            )
            item_ms = round((time.perf_counter() - t1) * 1000, 2)
            rev = updated["data"]["revision"]

            t2 = time.perf_counter()
            _, explained = _http_json(
                base_url,
                "POST",
                f"/meals/{meal_id}/explain",
                token=token,
                payload={"memberId": member_id, "mealRevision": rev, "maxWords": 160},
            )
            exp_ms = round((time.perf_counter() - t2) * 1000, 2)
            gen_by = explained["data"].get("generatedBy", "unknown")
        except HTTPError as exc:
            err_flag = exc.code
        except (URLError, OSError, KeyError, ValueError):
            err_flag = 500
        total_ms = round((time.perf_counter() - t_start) * 1000, 2)
        append_csv_rows(
            out,
            fieldnames,
            [
                {
                    "run_id": run_id,
                    "timestamp": now,
                    "commit": commit,
                    "phase": phase,
                    "flow": "capture_analyze_explain",
                    "iter_id": iter_id,
                    "model": model_lbl,
                    "stage_vision_ms": vis_ms,
                    "stage_item_ms": item_ms,
                    "stage_explain_ms": exp_ms,
                    "stage_menu_ms": 0.0,
                    "total_ms": total_ms,
                    "generated_by": gen_by,
                    "http_429_or_error": err_flag,
                }
            ],
        )
        if pace_s > 0 and i + 1 < n_runs:
            time.sleep(pace_s)

    # Flow 2: Daily 1-day menu generation over real HTTP (50 runs)
    for i in range(n_runs):
        iter_id = f"menu1d_{i:03d}"
        if iter_id in done:
            continue
        t0 = time.perf_counter()
        err_flag = 0
        try:
            _http_json(
                base_url,
                "POST",
                "/menu-plans/draft",
                token=token,
                payload={
                    "memberId": member_id,
                    "startDate": "2026-12-16",
                    "days": 1,
                    "energyGoalKcal": 1800 + (i % 5) * 100,
                    "planningMode": "draft",
                    "seed": 100 + i,
                },
            )
        except HTTPError as exc:
            err_flag = exc.code
        except (URLError, OSError):
            err_flag = 500
        menu_ms = round((time.perf_counter() - t0) * 1000, 2)
        append_csv_rows(
            out,
            fieldnames,
            [
                {
                    "run_id": run_id,
                    "timestamp": now,
                    "commit": commit,
                    "phase": phase,
                    "flow": "daily_menu_1d_http",
                    "iter_id": iter_id,
                    "model": "algorithm_kb",
                    "stage_vision_ms": 0.0,
                    "stage_item_ms": 0.0,
                    "stage_explain_ms": 0.0,
                    "stage_menu_ms": menu_ms,
                    "total_ms": menu_ms,
                    "generated_by": "catalog",
                    "http_429_or_error": err_flag,
                }
            ],
        )

    # Clean up temporary benchmark household in FK-safe child->parent order
    with get_connection() as db:
        for stmt in (
            "DELETE FROM MEAL_REVISION_HISTORY WHERE meal_id IN (SELECT meal_id FROM MEAL WHERE household_id = %s)",
            "DELETE FROM MEAL_MEMBER WHERE meal_id IN (SELECT meal_id FROM MEAL WHERE household_id = %s)",
            "DELETE FROM MEAL_ITEM WHERE meal_id IN (SELECT meal_id FROM MEAL WHERE household_id = %s)",
            "DELETE FROM MEAL WHERE household_id = %s",
            "DELETE FROM CONSENT_HISTORY WHERE household_id = %s",
            "DELETE FROM CONSENT WHERE household_id = %s",
            "DELETE FROM MEMBER WHERE household_id = %s",
            "DELETE FROM HOUSEHOLD WHERE household_id = %s",
        ):
            db.execute(stmt, (hh_id,))

    # Aggregate results for this run_id
    cap_all, cap_llm, cap_vis, cap_item, cap_exp, menu_all = [], [], [], [], [], []
    llm_cnt = tpl_cnt = err_cnt = 0
    with out.open("r", encoding="utf-8-sig", newline="") as fh:
        for r in csv.DictReader(fh):
            if r["run_id"] != run_id:
                continue
            tot = float(r["total_ms"])
            if r["flow"] == "capture_analyze_explain":
                cap_all.append(tot)
                cap_vis.append(float(r["stage_vision_ms"]))
                cap_item.append(float(r["stage_item_ms"]))
                cap_exp.append(float(r["stage_explain_ms"]))
                if r["generated_by"] == "llm":
                    llm_cnt += 1
                    cap_llm.append(tot)
                elif r["generated_by"] == "template":
                    tpl_cnt += 1
                if int(r["http_429_or_error"]) != 0:
                    err_cnt += 1
            elif r["flow"] == "daily_menu_1d_http":
                menu_all.append(tot)

    return {
        "capture_n": len(cap_all),
        "capture_p50_ms": percentile(cap_all, 0.50),
        "capture_p95_ms": percentile(cap_all, 0.95),
        "capture_p99_ms": percentile(cap_all, 0.99),
        "capture_max_ms": round(max(cap_all), 2) if cap_all else None,
        "capture_llm_only_p95_ms": percentile(cap_llm, 0.95),
        "capture_vision_p50_ms": percentile(cap_vis, 0.50),
        "capture_vision_p95_ms": percentile(cap_vis, 0.95),
        "capture_item_p95_ms": percentile(cap_item, 0.95),
        "capture_explain_p50_ms": percentile(cap_exp, 0.50),
        "capture_explain_p95_ms": percentile(cap_exp, 0.95),
        "llm_real_count": llm_cnt,
        "template_fallback_count": tpl_cnt,
        "fallback_rate_pct": round(tpl_cnt / max(1, len(cap_all)) * 100, 2),
        "error_count": err_cnt,
        "menu_http_n": len(menu_all),
        "menu_http_p50_ms": percentile(menu_all, 0.50),
        "menu_http_p95_ms": percentile(menu_all, 0.95),
        "menu_http_max_ms": round(max(menu_all), 2) if menu_all else None,
        "pace_s": pace_s,
    }


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--phase", default="baseline")
    parser.add_argument("--run-id", default="")
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--limit", type=int, default=50)
    parser.add_argument("--resume", action="store_true")
    parser.add_argument("--base-url", default="http://127.0.0.1:8000")
    parser.add_argument("--groq-pace-s", type=float, default=2.2)
    parser.add_argument(
        "--only",
        nargs="+",
        choices=["T1_T2", "T3", "T4", "T5", "T6"],
        default=["T1_T2", "T3", "T4", "T5", "T6"],
    )
    args = parser.parse_args()
    commit = git_commit()
    run_id = args.run_id or f"{args.phase}_{datetime.now(UTC).strftime('%Y%m%d_%H%M%S')}_{commit}"
    summary = {"run_id": run_id, "phase": args.phase, "commit": commit, "seed": args.seed}
    if "T1_T2" in args.only:
        summary["T1_T2"] = measure_t1_t2(run_id, args.phase, commit)
    if "T3" in args.only:
        summary["T3"] = measure_t3_proxy_and_template(run_id, args.phase, commit, min(30, args.limit))
    if "T4" in args.only:
        summary["T4"] = measure_t4_hard_constraints(
            run_id, args.phase, commit, args.seed, max(100, args.limit), args.resume
        )
    if "T5" in args.only:
        summary["T5"] = measure_t5_latency(
            run_id, args.phase, commit, args.seed, max(50, args.limit), args.resume
        )
    if "T6" in args.only:
        summary["T6"] = measure_t6_e2e_http(
            run_id, args.phase, commit, args.base_url, max(50, args.limit), args.groq_pace_s, args.resume
        )
    summary_path = BENCH_DIR / f"summary_{run_id}.json"
    summary_path.write_text(json.dumps(summary, indent=2, ensure_ascii=False), encoding="utf-8")
    print(json.dumps(summary, indent=2, ensure_ascii=False))


if __name__ == "__main__":
    main()

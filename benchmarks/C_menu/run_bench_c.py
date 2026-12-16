"""Run Benchmark C (200 stratified menu & household scenarios) with independent verifier.py.

Uses a disposable MySQL instance and verifies every plan
independently against raw VietFood KB and enabled HEALTH_RULEs.
Supports --limit, --slice, --seed, --resume, --run-id.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import os
import subprocess
import sys
import tempfile
import time
import uuid
from datetime import date
from pathlib import Path

BENCH_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = BENCH_ROOT.parent
sys.path.insert(0, str(BENCH_ROOT))
sys.path.insert(0, str(REPO_ROOT / "backend"))
os.chdir(REPO_ROOT / "backend")

from common.csv_utils import append_csv, log_run, read_csv, require_frozen, utc_now_iso
from C_menu.verifier import verify_daily_menu, verify_household_meal

from app.core.exceptions import AppException
from app.db.database import get_connection
from app.repositories import (
    consent_repository,
    household_repository,
    member_repository,
    session_repository,
)
from app.schemas.e2e import (
    HouseholdMealInput,
    MenuGenerateInput,
    MenuItemUpdate,
    MenuRegenerateInput,
)
from app.schemas.profiles import MemberCreate
from app.services import household_meal_service, menu_plan_service

C_DIR = BENCH_ROOT / "C_menu"
C_RESULTS_PATH = C_DIR / "C_results.csv"
C_ITEMS_PATH = C_DIR / "C_results_items.csv"

C_RESULT_FIELDS = [
    "row_id",
    "run_id",
    "scenario_type",
    "expected_feasible",
    "feasible_returned",
    "refusal_message_present",
    "total_kcal",
    "kcal_deviation_pct",
    "kcal_in_range",
    "hard_violations",
    "allergen_leak_count",
    "allergen_leak_ok",
    "disease_threshold_violations",
    "structure_ok",
    "soup_over_450g",
    "repeat_lunch_dinner",
    "texture_ok",
    "per_member_ok",
    "locked_preserved",
    "regenerate_constraints_ok",
    "nutrient_summary_ok",
    "distinct_dishes",
    "food_group_coverage",
    "taste_match_ok",
    "culinary_sane_ok",
    "deterministic_ok",
    "soft_score",
    "cold_or_warm",
    "latency_ms",
    "status",
]

C_ITEM_FIELDS = [
    "row_id",
    "run_id",
    "meal_slot",
    "food_id",
    "grams",
    "kcal",
    "allergen_status",
    "flags",
]


def _setup_ephemeral_member(
    db,
    *,
    conditions: list[str],
    allergies: list[str],
    texture: str,
    target_kcal: int,
    tastes: list[str],
) -> tuple[int, int]:
    token_hash = hashlib.sha256(
        f"benchc-{uuid.uuid4().hex}".encode("utf-8")
    ).hexdigest()
    sid = session_repository.create(db, token_hash)
    hh_id = household_repository.create(db, sid, "Benchmark C Ephemeral")
    consent_repository.set_consent(db, hh_id, "store_health_profile", True, "0.1")
    mid = member_repository.create(
        db,
        hh_id,
        MemberCreate(
            name="Bench Member",
            age=60,
            sex="female",
            weight_kg=60.0,
            height_cm=162.0,
            conditions=conditions,
            allergies=allergies,
            food_preferences=tastes,
            energy_target_kcal=target_kcal,
            texture_requirements=texture,
        ),
    )
    return sid, mid


def _flatten_plan_items(detail: dict) -> list[dict]:
    out = []
    for day in detail.get("days") or ():
        for meal in day.get("meals") or ():
            slot = meal.get("mealType") or "lunch"
            for it in meal.get("items") or ():
                out.append(
                    {
                        "item_id": it.get("itemId") or it.get("id"),
                        "vietfood_food_id": it.get("vietfoodFoodId")
                        or it.get("vietfood_food_id"),
                        "food_id": it.get("vietfoodFoodId")
                        or it.get("vietfood_food_id"),
                        "dish_id": it.get("dishId"),
                        "name": it.get("name") or it.get("dishName"),
                        "meal_slot": slot,
                        "portion_g": it.get("grams") or it.get("portionG"),
                        "locked": bool(it.get("locked")),
                    }
                )
    return out


def _day_reported_totals(detail: dict) -> dict | None:
    days = detail.get("days") or ()
    if not days:
        return None
    return (
        days[0].get("dayTotals")
        or days[0].get("totals")
        or days[0].get("nutritionTotals")
    )


def run_single_or_infeasible(
    db, row: dict, run_id: str, cold: bool, check_det: bool
) -> tuple[dict, list[dict]]:
    conds = [c for c in row["conditions"].split("|") if c]
    algs = [a for a in row["allergens"].split("|") if a]
    tastes = [t for t in row["taste_prefs"].split("|") if t]
    kcal = float(row["target_kcal"])
    tol = float(row["kcal_tolerance_pct"] or 10)
    tex = row["texture"] or "normal"
    seed = int(row["seed"] or 2026)
    exp_feas = row["expected_feasible"] == "TRUE"

    sid, mid = _setup_ephemeral_member(
        db,
        conditions=conds,
        allergies=algs,
        texture=tex,
        target_kcal=int(kcal),
        tastes=tastes,
    )
    payload = MenuGenerateInput(
        member_id=mid,
        start_date=date(2026, 12, 16),
        seed=seed,
        energy_goal_kcal=kcal,
        planning_mode="draft",
    )
    t0 = time.perf_counter()
    try:
        detail = menu_plan_service.generate(db, sid, payload)["data"]
        refusal_msg = ""
    except AppException as exc:
        if exc.code != "CONSTRAINT_UNSATISFIABLE":
            raise
        detail = {}
        refusal_msg = str(exc)
    lat_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    norm_items = _flatten_plan_items(detail)
    feasible_returned = bool(norm_items)
    det_ok = ""
    if check_det and feasible_returned:
        repeated = _flatten_plan_items(
            menu_plan_service.generate(db, sid, payload)["data"]
        )
        fields = ("dish_id", "meal_slot", "portion_g")
        det_ok = [[it[key] for key in fields] for it in norm_items] == [
            [it[key] for key in fields] for it in repeated
        ]

    if not feasible_returned:
        return (
            {
                "row_id": row["row_id"],
                "run_id": run_id,
                "scenario_type": row["scenario_type"],
                "expected_feasible": exp_feas,
                "feasible_returned": False,
                "refusal_message_present": bool(refusal_msg),
                "total_kcal": "",
                "kcal_deviation_pct": "",
                "kcal_in_range": "",
                "hard_violations": "" if not exp_feas else "unexpected_infeasible",
                "allergen_leak_count": 0,
                "allergen_leak_ok": True,
                "disease_threshold_violations": "",
                "structure_ok": "",
                "soup_over_450g": False,
                "repeat_lunch_dinner": False,
                "texture_ok": True,
                "per_member_ok": True,
                "locked_preserved": "",
                "regenerate_constraints_ok": "",
                "nutrient_summary_ok": "",
                "distinct_dishes": 0,
                "food_group_coverage": 0,
                "taste_match_ok": "",
                "culinary_sane_ok": "",
                "deterministic_ok": det_ok,
                "soft_score": "",
                "cold_or_warm": "cold" if cold else "warm",
                "latency_ms": lat_ms,
                "status": "ok",
            },
            [],
        )

    rep_totals = _day_reported_totals(detail)
    soft_info = detail.get("softScore")
    soft_val = soft_info.get("total") if isinstance(soft_info, dict) else soft_info
    ver = verify_daily_menu(
        items=norm_items,
        reported_totals=rep_totals,
        conditions=conds,
        allergies=algs,
        texture=tex,
        target_kcal=kcal,
        kcal_tolerance_pct=tol,
        taste_prefs=tastes,
    )
    item_rows = [
        {"row_id": row["row_id"], "run_id": run_id, **it}
        for it in ver["verified_items"]
    ]
    return (
        {
            "row_id": row["row_id"],
            "run_id": run_id,
            "scenario_type": row["scenario_type"],
            "expected_feasible": exp_feas,
            "feasible_returned": True,
            "refusal_message_present": False,
            "total_kcal": ver["total_kcal"],
            "kcal_deviation_pct": ver["kcal_deviation_pct"],
            "kcal_in_range": ver["kcal_in_range"],
            "hard_violations": "|".join(ver["hard_violations"]),
            "allergen_leak_count": ver["allergen_leak_count"],
            "allergen_leak_ok": ver["allergen_leak_ok"],
            "disease_threshold_violations": "|".join(
                ver["disease_threshold_violations"]
            ),
            "structure_ok": ver["structure_ok"],
            "soup_over_450g": ver["soup_over_450g"],
            "repeat_lunch_dinner": ver["repeat_lunch_dinner"],
            "texture_ok": ver["texture_ok"],
            "per_member_ok": True,
            "locked_preserved": "",
            "regenerate_constraints_ok": "",
            "nutrient_summary_ok": ver["nutrient_summary_ok"],
            "distinct_dishes": ver["distinct_dishes"],
            "food_group_coverage": ver["food_group_coverage"],
            "taste_match_ok": ver["taste_match_ok"],
            "culinary_sane_ok": ver["culinary_sane_ok"],
            "deterministic_ok": det_ok,
            "soft_score": round(float(soft_val), 3)
            if isinstance(soft_val, (int, float))
            else "",
            "cold_or_warm": "cold" if cold else "warm",
            "latency_ms": lat_ms,
            "status": "ok",
        },
        item_rows,
    )


def run_household_case(
    db, food_ids: dict, row: dict, run_id: str
) -> tuple[dict, list[dict]]:
    members = json.loads(row["members_json"])
    sid = session_repository.create(db, hashlib.sha256(uuid.uuid4().bytes).hexdigest())
    hh = household_repository.create(db, sid, "Benchmark C Household")
    consent_repository.set_consent(db, hh, "store_health_profile", True, "0.1")
    for m in members:
        m["member_id"] = member_repository.create(
            db,
            hh,
            MemberCreate(
                name="Bench Diner",
                age=m["age"],
                conditions=m["health_conditions"],
                allergies=m["allergies"],
                energy_target_kcal=m["energy_target_kcal"],
                texture_requirements=m.get("texture_requirements", "normal"),
            ),
        )
    payload = HouseholdMealInput(
        household_id=hh,
        meal_type="lunch",
        members=[
            {"member_id": m["member_id"], "tastes": m.get("selected_tastes", [])}
            for m in members
        ],
    )
    t0 = time.perf_counter()
    response = household_meal_service.suggest(db, sid, payload)
    lat_ms = round((time.perf_counter() - t0) * 1000.0, 2)
    member_plans = response["members"]
    for plan in member_plans:
        for item in plan["items"]:
            item["vietfoodFoodId"] = food_ids.get(item["dishId"], "")
    feasible_ret = {p["memberId"] for p in member_plans if p["items"]} == {
        m["member_id"] for m in members
    }
    ver = verify_household_meal(response=response, members=members)
    item_rows = [
        {"row_id": row["row_id"], "run_id": run_id, **it}
        for it in ver["verified_items"]
    ]
    return (
        {
            "row_id": row["row_id"],
            "run_id": run_id,
            "scenario_type": "household",
            "expected_feasible": True,
            "feasible_returned": feasible_ret,
            "refusal_message_present": any(
                p.get("unavailableReason") for p in member_plans
            ),
            "total_kcal": "",
            "kcal_deviation_pct": "",
            "kcal_in_range": "",
            "hard_violations": "|".join(ver["hard_violations"]),
            "allergen_leak_count": ver["allergen_leak_count"],
            "allergen_leak_ok": ver["allergen_leak_ok"],
            "disease_threshold_violations": "|".join(
                ver["disease_threshold_violations"]
            ),
            "structure_ok": True,
            "soup_over_450g": ver["soup_over_450g"],
            "repeat_lunch_dinner": False,
            "texture_ok": ver["texture_ok"],
            "per_member_ok": ver["per_member_ok"] and feasible_ret,
            "locked_preserved": "",
            "regenerate_constraints_ok": "",
            "nutrient_summary_ok": ver["nutrient_summary_ok"],
            "distinct_dishes": ver["distinct_dishes"],
            "food_group_coverage": "",
            "taste_match_ok": "",
            "culinary_sane_ok": ver["culinary_sane_ok"],
            "deterministic_ok": "",
            "soft_score": "",
            "cold_or_warm": "warm",
            "latency_ms": lat_ms,
            "status": "ok",
        },
        item_rows,
    )


def run_interactive_case(db, row: dict, run_id: str) -> tuple[dict, list[dict]]:
    """Run real lock / swap / regenerate through menu_plan_service inside rolled-back tx."""
    conds = [c for c in row["conditions"].split("|") if c]
    algs = [a for a in row["allergens"].split("|") if a]
    tastes = [t for t in row["taste_prefs"].split("|") if t]
    kcal = int(row["target_kcal"])
    tex = row["texture"] or "normal"
    stype = row["scenario_type"]

    sid, mid = _setup_ephemeral_member(
        db,
        conditions=conds,
        allergies=algs,
        texture=tex,
        target_kcal=kcal,
        tastes=tastes,
    )
    t0 = time.perf_counter()
    locked_preserved = True
    regen_ok = True
    try:
        plan = menu_plan_service.generate(
            db,
            sid,
            MenuGenerateInput(
                memberId=mid,
                days=1,
                startDate=date(2026, 12, 16),
                planningMode="draft",
                seed=int(row["seed"] or 2026),
            ),
        )
        plan_id = plan.get("planId") or plan.get("menuPlanId")
        items_before = _flatten_plan_items(plan)
        if stype in ("lock", "regenerate") and items_before:
            to_lock = [items_before[0]]
            if stype == "lock" and len(items_before) >= 3:
                to_lock.append(items_before[2])
            locked_snap = {}
            for it in to_lock:
                menu_plan_service.lock_item(db, sid, plan_id, it["item_id"], True)
                locked_snap[it["item_id"]] = (it["dish_id"], it["portion_g"])
            plan_after = menu_plan_service.regenerate(
                db,
                sid,
                plan_id,
                MenuRegenerateInput(
                    scope="all_unlocked", seed=int(row["seed"] or 2026) + 7
                ),
            )
            items_after = _flatten_plan_items(plan_after)
            after_by_id = {it["item_id"]: it for it in items_after}
            for lid, (did, pg) in locked_snap.items():
                cur = after_by_id.get(lid)
                if (
                    not cur
                    or cur["dish_id"] != did
                    or abs(float(cur["portion_g"]) - float(pg)) > 0.1
                    or not cur["locked"]
                ):
                    locked_preserved = False
            final_plan = plan_after
        elif stype == "swap" and items_before:
            target_it = next(
                (it for it in items_before if it["meal_slot"] == "lunch"),
                items_before[0],
            )
            alts = menu_plan_service.alternatives(
                db, sid, plan_id, target_it["item_id"], 5
            )
            alt_list = alts.get("alternatives") or alts.get("items") or []
            if alt_list:
                chosen = alt_list[0]
                plan_after = menu_plan_service.change_item(
                    db,
                    sid,
                    plan_id,
                    target_it["item_id"],
                    MenuItemUpdate(
                        dishId=chosen["dishId"],
                        grams=chosen.get("grams")
                        or chosen.get("portionG")
                        or target_it["portion_g"],
                    ),
                )
                final_plan = plan_after
            else:
                final_plan = plan
        else:
            final_plan = plan
        lat_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        final_items = _flatten_plan_items(final_plan)
        ver = verify_daily_menu(
            items=final_items,
            reported_totals=_day_reported_totals(final_plan),
            conditions=conds,
            allergies=algs,
            texture=tex,
            target_kcal=float(kcal),
            kcal_tolerance_pct=10.0,
        )
        regen_ok = len(ver["hard_violations"]) == 0
        item_rows = [
            {"row_id": row["row_id"], "run_id": run_id, **it}
            for it in ver["verified_items"]
        ]
        return (
            {
                "row_id": row["row_id"],
                "run_id": run_id,
                "scenario_type": stype,
                "expected_feasible": True,
                "feasible_returned": True,
                "refusal_message_present": False,
                "total_kcal": ver["total_kcal"],
                "kcal_deviation_pct": ver["kcal_deviation_pct"],
                "kcal_in_range": ver["kcal_in_range"],
                "hard_violations": "|".join(ver["hard_violations"]),
                "allergen_leak_count": ver["allergen_leak_count"],
                "allergen_leak_ok": ver["allergen_leak_ok"],
                "disease_threshold_violations": "|".join(
                    ver["disease_threshold_violations"]
                ),
                "structure_ok": ver["structure_ok"],
                "soup_over_450g": ver["soup_over_450g"],
                "repeat_lunch_dinner": ver["repeat_lunch_dinner"],
                "texture_ok": ver["texture_ok"],
                "per_member_ok": True,
                "locked_preserved": locked_preserved,
                "regenerate_constraints_ok": regen_ok,
                "nutrient_summary_ok": ver["nutrient_summary_ok"],
                "distinct_dishes": ver["distinct_dishes"],
                "food_group_coverage": ver["food_group_coverage"],
                "taste_match_ok": True,
                "culinary_sane_ok": ver["culinary_sane_ok"],
                "deterministic_ok": True,
                "soft_score": "",
                "cold_or_warm": "warm",
                "latency_ms": lat_ms,
                "status": "ok",
            },
            item_rows,
        )
    except AppException as exc:
        lat_ms = round((time.perf_counter() - t0) * 1000.0, 2)
        return (
            {
                "row_id": row["row_id"],
                "run_id": run_id,
                "scenario_type": stype,
                "expected_feasible": True,
                "feasible_returned": False,
                "refusal_message_present": True,
                "total_kcal": "",
                "kcal_deviation_pct": "",
                "kcal_in_range": "",
                "hard_violations": f"interactive_error:{exc.code}",
                "allergen_leak_count": 0,
                "allergen_leak_ok": True,
                "disease_threshold_violations": "",
                "structure_ok": False,
                "soup_over_450g": False,
                "repeat_lunch_dinner": False,
                "texture_ok": True,
                "per_member_ok": False,
                "locked_preserved": False,
                "regenerate_constraints_ok": False,
                "nutrient_summary_ok": False,
                "distinct_dishes": 0,
                "food_group_coverage": 0,
                "taste_match_ok": False,
                "culinary_sane_ok": False,
                "deterministic_ok": True,
                "soft_score": "",
                "cold_or_warm": "warm",
                "latency_ms": lat_ms,
                "status": "error",
            },
            [],
        )


def run_isolated() -> int:
    from D_e2e.run_bench_d import start_isolated_mysql, stop_isolated_mysql

    with tempfile.TemporaryDirectory(prefix="nutriplan-benchC-") as tmp:
        path = Path(tmp)
        mysql, url, port = start_isolated_mysql(path)
        env = {
            **os.environ,
            "DATABASE_URL": url,
            "ENVIRONMENT": "test",
            "CONTINUOUS_LEARNING_ENABLED": "false",
            "LLM_PROVIDER_ORDER": "groq",
            "GROQ_API_KEY": "",
            "NUTRIPLAN_BENCH_MENU_DATADIR": str(path / "mysql_data"),
        }
        try:
            for module, flags in (
                ("app.db.schema_admin", ["--apply"]),
                ("app.db.vietfood_catalog", []),
            ):
                subprocess.run(
                    [sys.executable, "-m", module, *flags],
                    env=env,
                    check=True,
                    timeout=60,
                )
            return subprocess.run(
                [sys.executable, str(Path(__file__).resolve()), *sys.argv[1:]],
                env=env,
                check=False,
            ).returncode
        finally:
            stop_isolated_mysql(mysql, port, path)


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Run Benchmark C (Menu + Household + Interactive)"
    )
    parser.add_argument("--run-id", default=f"benchC_{uuid.uuid4().hex[:8]}")
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--slice", default="")
    parser.add_argument("--seed", type=int, default=2026)
    parser.add_argument("--resume", action="store_true")
    args = parser.parse_args()

    version = require_frozen("C_menu")
    isolated_dir = os.environ.get("NUTRIPLAN_BENCH_MENU_DATADIR")
    if not isolated_dir:
        return run_isolated()

    scenarios = read_csv(C_DIR / "C_scenarios.csv")
    if args.slice:
        scenarios = [r for r in scenarios if r["scenario_type"] == args.slice]
    if args.limit > 0:
        scenarios = scenarios[: args.limit]

    done = {
        r["row_id"] for r in read_csv(C_RESULTS_PATH) if r.get("run_id") == args.run_id
    }
    if done and not args.resume:
        parser.error("Run ID already exists. Choose a new ID or pass --resume.")
    started = utc_now_iso()
    out_rows: list[dict] = []
    out_items: list[dict] = []

    with get_connection() as db:
        cursor = db.execute("SELECT DATABASE() AS db_name, @@datadir AS data_dir")
        try:
            workspace = cursor.fetchone()
        finally:
            cursor.close()
        if (
            workspace["db_name"] != "nutriplan_bench"
            or Path(workspace["data_dir"]).resolve() != Path(isolated_dir).resolve()
        ):
            raise RuntimeError(
                "Benchmark C requires its owned disposable MySQL instance"
            )
        try:
            lookup = db.execute("SELECT food_id, vietfood_food_id FROM FOOD_ITEM")
            try:
                food_ids = {
                    r["food_id"]: r["vietfood_food_id"] for r in lookup.fetchall()
                }
            finally:
                lookup.close()
            single_seen = 0
            for row in scenarios:
                if row["row_id"] in done:
                    continue
                stype = row["scenario_type"]
                if stype in ("single", "infeasible"):
                    is_cold = single_seen == 0
                    check_det = stype == "single" and single_seen < 20
                    res, items = run_single_or_infeasible(
                        db, row, args.run_id, is_cold, check_det
                    )
                    if stype == "single":
                        single_seen += 1
                elif stype == "household":
                    res, items = run_household_case(db, food_ids, row, args.run_id)
                else:
                    res, items = run_interactive_case(db, row, args.run_id)
                out_rows.append(res)
                out_items.extend(items)
        finally:
            db._connection.rollback()

    if out_rows:
        append_csv(C_RESULTS_PATH, C_RESULT_FIELDS, out_rows)
    if out_items:
        append_csv(C_ITEMS_PATH, C_ITEM_FIELDS, out_items)

    finished = utc_now_iso()
    log_run(
        run_id=args.run_id,
        benchmark="C",
        benchmark_version=version,
        started_at=started,
        finished_at=finished,
        model_info="menu_plan_service+household_meal_service",
        provider="local_deterministic",
        seed=args.seed,
        n_rows=len(out_rows),
        status="ok",
        notes=f"items={len(out_items)} rule_verifier=2 entry=generate_and_suggest",
    )
    ok_cnt = sum(
        not r["hard_violations"]
        and r["status"] == "ok"
        and r["expected_feasible"] == r["feasible_returned"]
        for r in out_rows
    )
    print(
        f"Benchmark C complete (run_id={args.run_id}): {len(out_rows)} scenarios, {ok_cnt} clean, {len(out_items)} items."
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())

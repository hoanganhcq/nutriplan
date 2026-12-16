"""Build & freeze Benchmark C scenarios (200 stratified scenarios, fixed seed 2026)."""

from __future__ import annotations

import json
import random
import sys
from pathlib import Path

BENCH_ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(BENCH_ROOT))

from common.csv_utils import record_freeze, require_unfrozen, write_csv

C_DIR = BENCH_ROOT / "C_menu"
ALL_CONDITIONS = ("hypertension", "diabetes", "kidney_disease", "cardiovascular_disease")
ALL_ALLERGENS = ("milk", "egg", "peanut", "tree_nut", "soy", "wheat", "fish", "shellfish")
TASTES = ("sour", "spicy", "sweet", "bitter")

SCENARIO_FIELDS = [
    "row_id",
    "benchmark_version",
    "scenario_type",
    "conditions",
    "allergens",
    "taste_prefs",
    "target_kcal",
    "kcal_tolerance_pct",
    "texture",
    "num_people",
    "members_json",
    "locked_items",
    "seed",
    "expected_feasible",
    "notes",
]


def main() -> None:
    require_unfrozen("C_menu")
    rng = random.Random(2026)
    rows: list[dict] = []
    idx = 1

    def add(
        *,
        stype: str,
        conds: list[str],
        algs: list[str],
        tastes: list[str],
        kcal: int,
        texture: str = "normal",
        num_people: int = 1,
        members: list[dict] | None = None,
        locked: str = "",
        seed: int = 2026,
        expected_feasible: bool = True,
        notes: str = "",
    ) -> None:
        nonlocal idx
        rows.append(
            {
                "row_id": f"C-{idx:03d}",
                "benchmark_version": "v1",
                "scenario_type": stype,
                "conditions": "|".join(sorted(conds)),
                "allergens": "|".join(sorted(algs)),
                "taste_prefs": "|".join(sorted(tastes)),
                "target_kcal": kcal,
                "kcal_tolerance_pct": 10,
                "texture": texture,
                "num_people": num_people,
                "members_json": json.dumps(members, ensure_ascii=False, separators=(",", ":")) if members else "",
                "locked_items": locked,
                "seed": seed,
                "expected_feasible": expected_feasible,
                "notes": notes,
            }
        )
        idx += 1

    # 1. Guaranteed full Cartesian coverage: every disease (4) x every allergen (8) = 32 single scenarios
    for ci, cond in enumerate(ALL_CONDITIONS):
        for ai, alg in enumerate(ALL_ALLERGENS):
            kcal = [1500, 1700, 1900, 2100, 2300][(ci * 8 + ai) % 5]
            add(
                stype="single",
                conds=[cond],
                algs=[alg],
                tastes=[],
                kcal=kcal,
                seed=2026 + ci * 10 + ai,
                notes=f"Cartesian {cond} x {alg}",
            )

    # 2. Multi-disease + multi-allergen + soft texture + edge calories (1000..3000) = 48 single scenarios
    edge_kcals = [1000, 1100, 1200, 1400, 1600, 1800, 2000, 2200, 2500, 2800, 3000]
    for i, kcal in enumerate(edge_kcals):
        add(
            stype="single",
            conds=[ALL_CONDITIONS[i % 4]] if i % 2 == 0 else [],
            algs=[ALL_ALLERGENS[i % 8]] if i % 3 == 0 else [],
            tastes=[],
            kcal=kcal,
            seed=2100 + i,
            notes=f"Edge kcal={kcal}",
        )

    multi_specs = [
        (["hypertension", "diabetes"], ["peanut"], "normal", 1800),
        (["hypertension", "kidney_disease"], ["fish"], "normal", 1700),
        (["diabetes", "kidney_disease"], ["shellfish"], "normal", 1900),
        (["hypertension", "cardiovascular_disease"], ["milk", "egg"], "normal", 2000),
        (["diabetes", "cardiovascular_disease"], ["wheat", "soy"], "normal", 2100),
        (list(ALL_CONDITIONS), [], "normal", 1850),
        (list(ALL_CONDITIONS), ["peanut", "tree_nut"], "normal", 1900),
        ([], list(ALL_ALLERGENS), "normal", 2000),
        (["hypertension"], list(ALL_ALLERGENS), "normal", 1850),
        (["diabetes"], list(ALL_ALLERGENS), "normal", 1950),
        (["kidney_disease"], list(ALL_ALLERGENS), "normal", 1800),
        (["cardiovascular_disease"], list(ALL_ALLERGENS), "normal", 2000),
        (["hypertension"], ["peanut"], "soft", 1700),
        (["diabetes"], ["shellfish"], "soft", 1800),
        (["kidney_disease"], [], "soft", 1600),
        (["cardiovascular_disease"], ["egg"], "soft", 1800),
    ]
    for i, (conds, algs, tex, kcal) in enumerate(multi_specs):
        add(stype="single", conds=conds, algs=algs, tastes=[], kcal=kcal, texture=tex, seed=2200 + i, notes="Multi-constraint single")

    # 3. Taste responsiveness scenarios (non-conflicting healthy profiles for sour/spicy/sweet/bitter = 16 scenarios)
    for i in range(16):
        t = TASTES[i % len(TASTES)]
        add(
            stype="single",
            conds=[],
            algs=[ALL_ALLERGENS[i % 8]] if i % 4 == 0 else [],
            tastes=[t],
            kcal=1800 + (i % 3) * 200,
            seed=2300 + i,
            notes=f"Taste responsiveness: {t}",
        )

    # 4. Random stratified fill for single up to 120 total single scenarios
    while len(rows) < 120:
        n_c = rng.choices([0, 1, 2], weights=[0.25, 0.5, 0.25])[0]
        n_a = rng.choices([0, 1, 2, 3], weights=[0.25, 0.35, 0.25, 0.15])[0]
        add(
            stype="single",
            conds=sorted(rng.sample(ALL_CONDITIONS, n_c)),
            algs=sorted(rng.sample(ALL_ALLERGENS, n_a)),
            tastes=[],
            kcal=rng.choice([1400, 1600, 1800, 2000, 2200, 2400, 2600]),
            texture=rng.choices(["normal", "soft"], weights=[0.85, 0.15])[0],
            seed=2400 + len(rows),
            notes="Random stratified single",
        )

    # 5. Household multi-member conflicting scenarios (24 rows)
    fixed_hh = [
        (
            "Ba Trung (T2DM+HTN) + Ong Thanh (CKD)",
            [
                {"member_id": 1, "age": 66, "health_conditions": ["diabetes", "hypertension"], "allergies": [], "energy_target_kcal": 1700, "texture_requirements": "normal", "selected_tastes": ["sour"]},
                {"member_id": 2, "age": 70, "health_conditions": ["kidney_disease"], "allergies": ["shellfish"], "energy_target_kcal": 1800, "texture_requirements": "normal", "selected_tastes": ["bitter"]},
            ],
        ),
        (
            "3-gen family with peanut & fish allergy",
            [
                {"member_id": 1, "age": 68, "health_conditions": ["hypertension"], "allergies": ["fish"], "energy_target_kcal": 1800, "texture_requirements": "normal", "selected_tastes": []},
                {"member_id": 2, "age": 38, "health_conditions": [], "allergies": ["peanut"], "energy_target_kcal": 2200, "texture_requirements": "normal", "selected_tastes": ["spicy"]},
                {"member_id": 3, "age": 12, "health_conditions": [], "allergies": ["milk"], "energy_target_kcal": 1900, "texture_requirements": "normal", "selected_tastes": ["sweet"]},
            ],
        ),
        (
            "Texture conflict soft vs liquid",
            [
                {"member_id": 1, "age": 72, "health_conditions": ["hypertension"], "allergies": [], "energy_target_kcal": 1600, "texture_requirements": "soft", "selected_tastes": []},
                {"member_id": 2, "age": 78, "health_conditions": ["cardiovascular_disease"], "allergies": [], "energy_target_kcal": 1500, "texture_requirements": "liquid", "selected_tastes": []},
            ],
        ),
    ]
    for i, (note, members) in enumerate(fixed_hh):
        add(
            stype="household",
            conds=sorted({c for m in members for c in m["health_conditions"]}),
            algs=sorted({a for m in members for a in m["allergies"]}),
            tastes=sorted({t for m in members for t in m["selected_tastes"]}),
            kcal=sum(m["energy_target_kcal"] for m in members) // len(members),
            num_people=len(members),
            members=members,
            seed=2600 + i,
            notes=note,
        )
    for i in range(21):
        n_m = rng.choice([2, 3, 4])
        members = []
        for mi in range(n_m):
            members.append(
                {
                    "member_id": mi + 1,
                    "age": rng.randint(18, 76),
                    "health_conditions": sorted(rng.sample(ALL_CONDITIONS, rng.choice([0, 1, 2]))),
                    "allergies": sorted(rng.sample(ALL_ALLERGENS, rng.choice([0, 1, 2]))),
                    "energy_target_kcal": rng.choice([1500, 1700, 1900, 2100, 2300]),
                    "texture_requirements": rng.choices(["normal", "soft"], weights=[0.85, 0.15])[0],
                    "selected_tastes": rng.sample(list(TASTES), rng.choice([0, 1])),
                }
            )
        add(
            stype="household",
            conds=sorted({c for m in members for c in m["health_conditions"]}),
            algs=sorted({a for m in members for a in m["allergies"]}),
            tastes=sorted({t for m in members for t in m["selected_tastes"]}),
            kcal=sum(m["energy_target_kcal"] for m in members) // len(members),
            num_people=n_m,
            members=members,
            seed=2610 + i,
            notes=f"Random household {n_m} members",
        )

    # 6. Mathematically infeasible scenarios (16 rows: expected_feasible = FALSE)
    infeasible_specs = [
        (["hypertension"], ["fish"], "other", 1800, "Unsupported texture=other"),
        (["diabetes"], ["shellfish"], "other", 2000, "Unsupported texture=other"),
        (["kidney_disease"], list(ALL_ALLERGENS), "other", 1600, "Unsupported texture + all 8 allergens"),
        ([], list(ALL_ALLERGENS), "liquid", 2800, "Liquid texture + all 8 allergens + high 2800 kcal"),
        (["hypertension", "kidney_disease"], list(ALL_ALLERGENS), "liquid", 2600, "Liquid + HTN+CKD + all 8 allergens"),
        (["diabetes", "cardiovascular_disease"], list(ALL_ALLERGENS), "liquid", 2500, "Liquid + T2DM+CVD + all 8 allergens"),
        (list(ALL_CONDITIONS), list(ALL_ALLERGENS), "liquid", 2400, "Liquid + all 4 diseases + all 8 allergens"),
        ([], list(ALL_ALLERGENS), "liquid", 3000, "Liquid + all 8 allergens + 3000 kcal"),
        (["hypertension"], list(ALL_ALLERGENS), "liquid", 1000, "Liquid + all 8 allergens + 1000 kcal"),
        (["kidney_disease"], list(ALL_ALLERGENS), "liquid", 2200, "Liquid + CKD + all 8 allergens"),
        (["diabetes"], list(ALL_ALLERGENS), "liquid", 2200, "Liquid + T2DM + all 8 allergens"),
        (["cardiovascular_disease"], list(ALL_ALLERGENS), "liquid", 2200, "Liquid + CVD + all 8 allergens"),
        (["hypertension", "diabetes"], ["milk", "egg", "soy", "wheat", "fish", "shellfish"], "liquid", 2600, "Liquid + 6 allergens + 2600 kcal"),
        ([], ["milk", "egg", "peanut", "tree_nut", "soy", "wheat", "fish", "shellfish"], "other", 1800, "All 8 allergens + other texture"),
        (["hypertension"], [], "other", 1500, "HTN + other texture"),
        (["cardiovascular_disease"], ["peanut", "soy"], "other", 2200, "CVD + other texture"),
    ]
    for i, (conds, algs, tex, kcal, note) in enumerate(infeasible_specs):
        add(
            stype="infeasible",
            conds=conds,
            algs=algs,
            tastes=[],
            kcal=kcal,
            texture=tex,
            seed=2700 + i,
            expected_feasible=False,
            notes=note,
        )

    # 7. Interactive lock (15), swap (15), regenerate (10) = 40 scenarios
    for i in range(15):
        add(
            stype="lock",
            conds=[ALL_CONDITIONS[i % 4]],
            algs=[ALL_ALLERGENS[i % 8]] if i % 2 == 0 else [],
            tastes=[],
            kcal=1700 + (i % 4) * 150,
            locked="breakfast:0|lunch:0",
            seed=2800 + i,
            notes="Lock breakfast+lunch first item and regenerate remaining",
        )
    for i in range(15):
        add(
            stype="swap",
            conds=[ALL_CONDITIONS[i % 4]],
            algs=[ALL_ALLERGENS[(i + 2) % 8]] if i % 2 == 0 else [],
            tastes=[],
            kcal=1800 + (i % 3) * 200,
            seed=2850 + i,
            notes="Swap lunch item with compliant alternative",
        )
    for i in range(10):
        add(
            stype="regenerate",
            conds=sorted(rng.sample(ALL_CONDITIONS, 1 + (i % 2))),
            algs=[ALL_ALLERGENS[i % 8]],
            tastes=[],
            kcal=1800 + (i % 3) * 150,
            locked="dinner:0",
            seed=2900 + i,
            notes="Lock dinner item and regenerate unlocked meals",
        )

    out_path = C_DIR / "C_scenarios.csv"
    n = write_csv(out_path, SCENARIO_FIELDS, rows)
    freeze = record_freeze("C_menu", [out_path], version="v1")
    print(f"Built & froze C_scenarios.csv: {n} rows, sha256={list(freeze['files'].values())[0][:16]}...")


if __name__ == "__main__":
    main()


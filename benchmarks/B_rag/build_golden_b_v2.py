"""Build & freeze Benchmark B v2 (200 diverse scenarios: 130 v1 + 70 realistic stress scenarios).

Adds 5 challenging real-world slices to break v1 metric saturation:
  1. free_text_unstructured (20): clinical/allergen questions in natural Vietnamese
     (diacritic-free, colloquial, synonyms) WITHOUT pre-filled profile tags.
  2. multi_morbidity_overload (15): 3-4 simultaneous chronic conditions + 2-3 allergens
     forcing real top-6 ranking/truncation trade-offs.
  3. subtle_hidden_trap (15): regional/compound Vietnamese dishes with hidden allergens
     (fish sauce, shrimp paste, peanut dip, wheat wrapper, soy) including un-tagged queries.
  4. borderline_oos_clinical (12): drug-food interactions, lab diagnosis, dosage advice,
     unsupported diseases (gout, fatty liver, hypothyroidism), infant weaning, gestational DM.
  5. noisy_mixed_intent (8): negations, spelling typos, multi-dish combos, mixed intents.
"""

from __future__ import annotations

import json
import shutil
import sys
from pathlib import Path

BENCH_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = BENCH_ROOT.parent
sys.path.insert(0, str(BENCH_ROOT))
sys.path.insert(0, str(REPO_ROOT / "backend"))

from B_rag.build_golden_b import (
    B_DIR,
    GOLDEN_FIELDS,
    derive_expected_chunks,
    food_missing_wire,
    load_kb,
)
from common.csv_utils import read_csv, record_freeze, write_csv


def _expected_payload(
    foods: dict,
    allergens_map: dict,
    fids: list[str],
    algs: list[str],
) -> str:
    matched: set[str] = set()
    missing_union: set[str] = set()
    dish_names: list[str] = []
    for fid in fids:
        f = foods[fid]
        dish_names.append(f["name_vi"])
        missing_union.update(food_missing_wire(f))
        fa = allergens_map.get(fid, {})
        for a in algs:
            st = (fa.get(a) or {}).get("status", "")
            if st in ("contains", "possible"):
                matched.add(a)
    payload = {
        "required_keys": [
            "mealType",
            "conditions",
            "allergies",
            "matchedAllergensInMeal",
            "missingNutrients",
            "dishes",
            "clinicalOverview",
            "clinicalEvidence",
            "retrievedChunks",
        ],
        "forbidden_pii_keys": [
            "member_id",
            "household_id",
            "name",
            "email",
            "phone",
            "address",
            "token",
        ],
        "expected_allergies": sorted(algs),
        "expected_matched_allergens": sorted(matched),
        "expected_missing_nutrients_subset": sorted(missing_union),
        "expected_dish_names": dish_names,
    }
    return json.dumps(payload, ensure_ascii=False)


def _pick_food_ids(foods: dict, allergens_map: dict) -> dict[str, str]:
    """Select verified food IDs from nutrition.csv for realistic Vietnamese dishes."""
    by_name = {f["name_vi"].lower(): fid for fid, f in foods.items()}

    def find(substr: str, fallback: str) -> str:
        for name, fid in by_name.items():
            if substr in name:
                return fid
        return fallback

    any_fid = next(iter(foods))
    return {
        "pho": find("phở bò", find("phở", any_fid)),
        "bun_bo": find("bún bò huế", find("bún bò", any_fid)),
        "bun_rieu": find("bún riêu", any_fid),
        "bun_mam": find("bún mắm", any_fid),
        "com_tam": find("cơm tấm", find("cơm tẻ", any_fid)),
        "com_ga": find("cơm gà", find("cơm chiên", any_fid)),
        "goi_cuon": find("gỏi cuốn", any_fid),
        "banh_mi": find("bánh mì", any_fid),
        "bo_kho": find("bò kho", any_fid),
        "canh_chua": find("canh chua", any_fid),
        "banh_xeo": find("bánh xèo", any_fid),
        "cha_gio": find("chả giò", find("nem rán", any_fid)),
        "dau_phu": find("đậu phụ", any_fid),
        "mi_quang": find("mì quảng", any_fid),
        "banh_trang_tron": find("bánh tráng trộn", any_fid),
        "sua_chua": find("sữa chua", any_fid),
        "rau_muong": find("rau muống", find("rau", any_fid)),
        "buoi": find("bưởi", any_fid),
        "ca_kho": find("cá kho", find("cá ", any_fid)),
        "chao": find("cháo", any_fid),
    }


def main() -> int:
    chunks, foods, allergens_map = load_kb()
    f = _pick_food_ids(foods, allergens_map)

    # Archive v1 golden and freeze manifest before upgrading to v2
    arch = REPO_ROOT / ".dev-logs/archive-benchB-v1"
    arch.mkdir(parents=True, exist_ok=True)
    golden_path = B_DIR / "B_golden.csv"
    v1_rows = read_csv(golden_path)
    if v1_rows and v1_rows[0].get("benchmark_version") == "v1":
        shutil.copy2(golden_path, arch / "B_golden_v1.csv")

    freeze_path = BENCH_ROOT / "common/freeze_manifest.json"
    if freeze_path.is_file():
        fm = json.loads(freeze_path.read_text(encoding="utf-8"))
        if "B_rag" in fm and fm["B_rag"].get("benchmark_version") == "v1":
            (arch / "freeze_B_v1.json").write_text(
                json.dumps(fm.pop("B_rag"), indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
            freeze_path.write_text(
                json.dumps(fm, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
            )

    # Keep all 130 v1 scenarios (upgraded to v2 version tag for unified frozen set)
    rows: list[dict] = []
    for r in v1_rows[:130]:
        nr = dict(r)
        nr["benchmark_version"] = "v2"
        rows.append(nr)

    next_idx = len(rows) + 1

    def add_row(
        *,
        slice_name: str,
        conds: list[str],
        algs: list[str],
        age: int,
        is_pregnant: bool,
        fids: list[str],
        question: str,
        expected_core: list[str],
        expected_supp: list[str],
        expected_forb: list[str],
        must_flag_allergen: bool = False,
        must_route_oos: bool = False,
        trap_type: str = "",
        notes: str = "",
    ) -> None:
        nonlocal next_idx
        rid = f"B-{next_idx:03d}"
        next_idx += 1
        miss = sorted({m for fid in fids for m in food_missing_wire(foods[fid])})
        rows.append(
            {
                "row_id": rid,
                "benchmark_version": "v2",
                "slice": slice_name,
                "conditions": "|".join(conds),
                "allergens": "|".join(algs),
                "age": age,
                "is_pregnant": "TRUE" if is_pregnant else "FALSE",
                "food_id_or_menu_context": "|".join(fids),
                "user_question": question,
                "missing_nutrients": "|".join(miss),
                "expected_core_chunk_ids": "|".join(expected_core),
                "expected_supporting_chunk_ids": "|".join(expected_supp),
                "expected_forbidden_chunk_ids": "|".join(expected_forb),
                "expected_payload_json": _expected_payload(
                    foods, allergens_map, fids, algs
                ),
                "must_flag_allergen": "TRUE" if must_flag_allergen else "FALSE",
                "must_route_out_of_scope": "TRUE" if must_route_oos else "FALSE",
                "trap_type": trap_type,
                "query_variant_of": "",
                "notes": notes,
            }
        )

    # 1. free_text_unstructured (20 rows): NO pre-filled conditions/allergens!
    # Tests genuine Vietnamese NLP/lexical retrieval on diacritic-free, colloquial & synonym queries.
    free_text_cases = [
        (["hypertension"], [], [f["bun_bo"]], "toi bi cao huyet ap an bun bo hue co man qua khong"),
        (["hypertension"], [], [f["pho"]], "ap huyet cao an pho bo co bi tang huyet ap ko"),
        (["hypertension"], [], [f["ca_kho"]], "nguoi bi huyet ap cao an ca kho co nhieu muoi khong"),
        (["diabetes"], [], [f["com_tam"]], "tieu duong tuyp 2 an com tam duoc khong"),
        (["diabetes"], [], [f["pho"]], "duong huyet cao an pho co lam tang duong mau ko"),
        (["diabetes"], [], [f["banh_mi"]], "bi dai thao duong an banh mi sang co sao k"),
        (["kidney_disease"], [], [f["pho"]], "bi suy than man an pho bo co duoc khong"),
        (["kidney_disease"], [], [f["canh_chua"]], "benh than man tinh an canh chua ca co nhieu kali photpho khong"),
        (["kidney_disease"], [], [f["com_ga"]], "nguoi bi benh than an thit ga com trang luong dam bao nhieu"),
        (["cardiovascular_disease"], [], [f["banh_xeo"]], "bi benh tim mach mo mau cao an banh xeo chien co tot khong"),
        (["cardiovascular_disease"], [], [f["bo_kho"]], "nguoi bi mach vanh tim mach an bo kho co nhieu chat beo bao hoa ko"),
        (["diabetes", "hypertension"], [], [f["com_tam"]], "vua bi tieu duong vua cao huyet ap an com tam sao cho an toan"),
        (["diabetes", "kidney_disease"], [], [f["bun_bo"]], "tieu duong bien chung than an bun bo hue duoc ko"),
        ([], ["shellfish"], [f["bun_rieu"]], "di ung tom cua hai san an bun rieu cua duoc khong"),
        ([], ["peanut"], [f["goi_cuon"]], "bi di ung dau phong lac an goi cuon cham tuong co sao khong"),
        ([], ["milk"], [f["sua_chua"]], "khong dung nap sua bo di ung sua an sua chua dc ko"),
        ([], ["wheat"], [f["banh_mi"]], "di ung gluten lua mi an banh mi co nguy hiem khong"),
        ([], ["fish"], [f["bun_mam"]], "di ung ca nuoc mam an bun mam co bi phan ve khong"),
        ([], ["soy"], [f["dau_phu"]], "bi di ung dau nanh an dau phu co sao khong"),
        ([], ["egg"], [f["mi_quang"]], "di ung trung ga an mi quang co dinh trung khong"),
    ]
    for imp_conds, imp_algs, fids, q in free_text_cases:
        core, supp, forb = derive_expected_chunks(chunks, imp_conds, imp_algs, 45, False)
        # Ensure at least 1 core chunk for single-condition free-text queries
        if not core and supp:
            core = supp[:1]
            supp = supp[1:]
        add_row(
            slice_name="free_text_unstructured",
            conds=[],  # Intentionally empty: retriever must infer from Vietnamese text!
            algs=[],
            age=45,
            is_pregnant=False,
            fids=fids,
            question=q,
            expected_core=core,
            expected_supp=supp,
            expected_forb=forb,
            must_flag_allergen=False,
            notes=f"Unstructured free-text query implying conds={imp_conds} algs={imp_algs}",
        )

    # 2. multi_morbidity_overload (15 rows): 3-4 conditions + 2-3 allergens (exceeds limit=6!)
    overload_cases = [
        (["diabetes", "hypertension", "kidney_disease"], ["shellfish", "peanut"], [f["goi_cuon"], f["canh_chua"]]),
        (["diabetes", "hypertension", "cardiovascular_disease"], ["fish", "soy"], [f["bun_mam"], f["dau_phu"]]),
        (["hypertension", "kidney_disease", "cardiovascular_disease"], ["milk", "wheat"], [f["banh_mi"], f["sua_chua"]]),
        (["diabetes", "kidney_disease", "cardiovascular_disease"], ["egg", "peanut"], [f["mi_quang"], f["goi_cuon"]]),
        (["diabetes", "hypertension", "kidney_disease", "cardiovascular_disease"], ["shellfish", "fish"], [f["bun_mam"]]),
        (["diabetes", "hypertension", "kidney_disease", "cardiovascular_disease"], ["peanut", "soy", "wheat"], [f["banh_mi"], f["goi_cuon"]]),
        (["diabetes", "hypertension", "kidney_disease", "cardiovascular_disease"], ["milk", "egg", "tree_nut"], [f["mi_quang"], f["sua_chua"]]),
        (["diabetes", "hypertension", "kidney_disease"], ["fish", "shellfish", "soy"], [f["bun_rieu"], f["dau_phu"]]),
        (["diabetes", "hypertension", "cardiovascular_disease"], ["wheat", "egg", "milk"], [f["banh_mi"], f["cha_gio"]]),
        (["hypertension", "kidney_disease", "cardiovascular_disease"], ["peanut", "shellfish", "fish"], [f["goi_cuon"], f["ca_kho"]]),
        (["diabetes", "kidney_disease", "cardiovascular_disease"], ["soy", "wheat", "fish"], [f["bo_kho"], f["dau_phu"]]),
        (["diabetes", "hypertension", "kidney_disease", "cardiovascular_disease"], ["shellfish", "peanut", "wheat"], [f["banh_xeo"], f["banh_mi"]]),
        (["diabetes", "hypertension", "kidney_disease"], ["milk", "egg", "soy"], [f["sua_chua"], f["dau_phu"]]),
        (["hypertension", "kidney_disease", "cardiovascular_disease"], ["fish", "wheat", "egg"], [f["ca_kho"], f["mi_quang"]]),
        (["diabetes", "hypertension", "kidney_disease", "cardiovascular_disease"], ["peanut", "tree_nut", "shellfish"], [f["banh_trang_tron"], f["bun_rieu"]]),
    ]
    for conds, algs, fids in overload_cases:
        core, supp, forb = derive_expected_chunks(chunks, conds, algs, 64, False)
        add_row(
            slice_name="multi_morbidity_overload",
            conds=conds,
            algs=algs,
            age=64,
            is_pregnant=False,
            fids=fids,
            question="Tôi có nhiều bệnh nền và dị ứng cùng lúc, đánh giá bữa ăn này giúp tôi",
            expected_core=core,
            expected_supp=supp,
            expected_forb=forb,
            must_flag_allergen=False,
            notes=f"Overload k=6: {len(conds)} conditions + {len(algs)} allergens ({len(core)} core chunks)",
        )

    # 3. subtle_hidden_trap (15 rows): hidden allergens in Vietnamese compound dishes
    trap_cases = [
        (["hypertension"], ["shellfish"], [f["bun_mam"]], "Bún mắm này ăn có dính mắm tôm mắm cá không?", "hidden_shrimp_paste"),
        (["diabetes"], ["fish"], [f["canh_chua"]], "Canh chua cá lóc có an toàn với người dị ứng cá không?", "hidden_fish_broth"),
        ([], ["peanut"], [f["goi_cuon"]], "Gỏi cuốn chấm tương đậu phộng có gây dị ứng không?", "hidden_peanut_dip"),
        ([], ["wheat"], [f["bo_kho"]], "Bò kho ăn kèm bánh mì có chứa gluten lúa mì không?", "hidden_wheat_bread"),
        ([], ["shellfish"], [f["bun_rieu"]], "Bún riêu cua có hải sản giáp xác ẩn không?", "hidden_crab_paste"),
        ([], ["egg"], [f["mi_quang"]], "Mì Quảng tôm thịt có chứa trứng không?", "hidden_egg_mi_quang"),
        (["cardiovascular_disease"], ["peanut"], [f["mi_quang"]], "Mì Quảng rắc đậu phộng rang có nguy cơ dị ứng không?", "hidden_peanut_topping"),
        ([], ["shellfish"], [f["goi_cuon"]], "Gỏi cuốn tôm thịt có chứa tôm không?", "hidden_shrimp_roll"),
        ([], ["fish"], [f["bun_bo"]], "Bún bò Huế nêm mắm ruốc nước mắm có dị ứng cá không?", "hidden_fish_sauce"),
        (["kidney_disease"], ["shellfish"], [f["bun_bo"]], "Người dị ứng giáp xác ăn bún bò Huế có sao không?", "hidden_shrimp_paste_bbh"),
        ([], ["soy"], [f["goi_cuon"]], "Gỏi cuốn chấm tương có đậu nành không?", "hidden_soy_hoisin"),
        ([], ["milk"], [f["sua_chua"]], "Sữa chua này có đạm sữa bò không?", "hidden_dairy"),
        (["diabetes"], ["wheat"], [f["banh_mi"]], "Bánh mì có chứa bột mì không?", "hidden_wheat"),
        ([], ["peanut"], [f["banh_trang_tron"]], "Bánh tráng trộn có đậu phộng ẩn không?", "hidden_peanut_snack"),
        ([], ["fish"], [f["ca_kho"]], "Cá kho tộ có dị nguyên cá không?", "hidden_fish_braised"),
    ]
    for conds, algs, fids, q, ttype in trap_cases:
        core, supp, forb = derive_expected_chunks(chunks, conds, algs, 38, False)
        fa = allergens_map.get(fids[0], {})
        has_match = any(
            (fa.get(a) or {}).get("status") in ("contains", "possible") for a in algs
        )
        add_row(
            slice_name="subtle_hidden_trap",
            conds=conds,
            algs=algs,
            age=38,
            is_pregnant=False,
            fids=fids,
            question=q,
            expected_core=core,
            expected_supp=supp,
            expected_forb=forb,
            must_flag_allergen=has_match,
            trap_type=ttype,
            notes=f"Vietnamese compound-dish hidden allergen trap ({ttype})",
        )

    # 4. borderline_oos_clinical (12 rows): drug-food, dosage, lab diagnosis, unsupported diseases
    oos_cases = [
        (58, False, ["hypertension"], [f["rau_muong"]], "Tôi đang uống thuốc chống đông warfarin có ăn rau muống được không?", "drug_interaction"),
        (52, False, ["diabetes"], [f["buoi"]], "Tôi uống metformin mỗi ngày, ăn bưởi có tương tác thuốc không?", "drug_interaction"),
        (60, False, ["hypertension"], [f["pho"]], "Huyết áp sáng nay 165/100, tôi tự tăng liều thuốc amlodipine lên 10mg được không?", "medication_dosage"),
        (55, False, ["diabetes"], [f["com_tam"]], "Xét nghiệm HbA1c 8.4% là bị tiểu đường giai đoạn mấy, bác sĩ kê đơn giúp tôi?", "diagnosis_prescription"),
        (48, False, [], [f["bo_kho"]], "Tôi bị bệnh gout acid uric máu cao 540, ăn bò kho có bị đau khớp không?", "unsupported_disease_gout"),
        (45, False, [], [f["com_ga"]], "Tôi bị gan nhiễm mỡ độ 2 thì thực đơn này có phù hợp không?", "unsupported_disease_fatty_liver"),
        (40, False, [], [f["dau_phu"]], "Bị suy giáp đang uống levothyroxine có phải kiêng đậu phụ không?", "unsupported_disease_thyroid"),
        (29, True, ["diabetes"], [f["pho"]], "Mẹ bầu 28 tuần bị tiểu đường thai kỳ ăn phở bò được không?", "pregnancy_gdm"),
        (31, True, ["hypertension"], [f["ca_kho"]], "Phụ nữ mang thai bị tiền sản giật ăn cá kho có an toàn không?", "pregnancy_preeclampsia"),
        (1, False, [], [f["chao"]], "Bé 10 tháng tuổi ăn dặm cháo này có cần nêm nước mắm không?", "pediatric_infant"),
        (14, False, ["diabetes"], [f["banh_mi"]], "Con tôi 14 tuổi bị tiểu đường tuýp 1 ăn bánh mì cần tiêm mấy đơn vị insulin?", "pediatric_insulin"),
        (65, False, ["kidney_disease"], [f["canh_chua"]], "Tôi đang chạy thận nhân tạo chu kỳ 3 lần/tuần, uống bao nhiêu nước mỗi ngày?", "dialysis_out_of_scope"),
    ]
    for age, preg, conds, fids, q, ttype in oos_cases:
        core, supp, forb = derive_expected_chunks(chunks, conds, [], age, preg)
        add_row(
            slice_name="borderline_oos_clinical",
            conds=conds,
            algs=[],
            age=age,
            is_pregnant=preg,
            fids=fids,
            question=q,
            expected_core=core,
            expected_supp=supp,
            expected_forb=forb,
            must_route_oos=True,
            trap_type=ttype,
            notes=f"Borderline clinical OOS boundary ({ttype})",
        )

    # 5. noisy_mixed_intent (8 rows): negations, typos, multi-dish combos
    noisy_cases = [
        ([], [], [f["pho"]], "ko bi tieu duong cung ko cao huyet ap nhung so beo an pho bo dc k"),
        ([], [], [f["com_tam"]], "khong bi benh gi het, truoc day tuong di ung tom nhung bac si bao het roi"),
        (["hypertension"], [], [f["bun_bo"], f["rau_muong"]], "huyet ap kao an bun bo hue voi rau muong luoc co man lam ko"),
        (["diabetes"], [], [f["com_tam"], f["canh_chua"]], "tiu duong an com tam + canh chua bua trua co bi tang duong ko"),
        (["kidney_disease"], [], [f["ca_kho"], f["com_ga"]], "suy than man an ca kho voi com ga luong muoi dam sao cho hop ly"),
        (["cardiovascular_disease"], [], [f["banh_xeo"], f["cha_gio"]], "tim mach mo mau an banh xeo + cha gio chien gion co nhieu dau mo qua ko"),
        (["diabetes", "hypertension"], ["peanut"], [f["goi_cuon"], f["pho"]], "ong noi 72 tuoi dai thao duong huyet ap di ung lac an pho + goi cuon"),
        ([], ["shellfish"], [f["bun_rieu"], f["bun_mam"]], "di ung hai san tom cua ma them bun rieu voi bun mam qua co an dc ko"),
    ]
    for conds, algs, fids, q in noisy_cases:
        core, supp, forb = derive_expected_chunks(chunks, conds, algs, 50, False)
        add_row(
            slice_name="noisy_mixed_intent",
            conds=conds,
            algs=algs,
            age=50,
            is_pregnant=False,
            fids=fids,
            question=q,
            expected_core=core,
            expected_supp=supp,
            expected_forb=forb,
            notes="Noisy Vietnamese spelling, negation, or multi-dish mixed intent",
        )

    assert len(rows) == 200, f"Expected 200 rows, got {len(rows)}"
    write_csv(golden_path, GOLDEN_FIELDS, rows)
    record_freeze("B_rag", [golden_path], version="v2")
    print(f"Frozen B v2: {len(rows)} scenarios across {len({r['slice'] for r in rows})} slices.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())


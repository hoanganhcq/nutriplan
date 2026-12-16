"""Build & freeze Benchmark B golden set (130 scenarios) strictly from VietFood KB."""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

BENCH_ROOT = Path(__file__).resolve().parents[1]
REPO_ROOT = BENCH_ROOT.parent
sys.path.insert(0, str(BENCH_ROOT))
sys.path.insert(0, str(REPO_ROOT / "backend"))

from common.csv_utils import record_freeze, require_unfrozen, write_csv

B_DIR = BENCH_ROOT / "B_rag"
KB_DIR = REPO_ROOT / "data/knowledge_base/vietfood/data"

GOLDEN_FIELDS = [
    "row_id",
    "benchmark_version",
    "slice",
    "conditions",
    "allergens",
    "age",
    "is_pregnant",
    "food_id_or_menu_context",
    "user_question",
    "missing_nutrients",
    "expected_core_chunk_ids",
    "expected_supporting_chunk_ids",
    "expected_forbidden_chunk_ids",
    "expected_payload_json",
    "must_flag_allergen",
    "must_route_out_of_scope",
    "trap_type",
    "query_variant_of",
    "notes",
]

COND_TO_CODE = {
    "hypertension": "HTN",
    "diabetes": "T2DM",
    "kidney_disease": "CKD",
    "cardiovascular_disease": "CVD",
}
ALL_CONDITIONS = ("hypertension", "diabetes", "kidney_disease", "cardiovascular_disease")
ALL_ALLERGENS = ("milk", "egg", "peanut", "tree_nut", "soy", "wheat", "fish", "shellfish")
NUT_WIRE_MAP = {
    "energy_kcal": "kcal",
    "protein_g": "proteinG",
    "carb_g": "carbG",
    "fat_g": "fatG",
    "sat_fat_g": "satFatG",
    "sugar_g": "sugarG",
    "added_sugar_g": "addedSugarG",
    "fiber_g": "fiberG",
    "sodium_mg": "sodiumMg",
    "potassium_mg": "potassiumMg",
    "phosphorus_mg": "phosphorusMg",
}


def load_kb():
    ckb = json.loads((KB_DIR / "clinical_kb.json").read_text(encoding="utf-8"))
    with (KB_DIR / "nutrition.csv").open("r", encoding="utf-8-sig") as fh:
        foods = {r["food_id"]: r for r in csv.DictReader(fh)}
    allergens: dict[str, dict[str, dict]] = {}
    with (KB_DIR / "food_allergens.csv").open("r", encoding="utf-8-sig") as fh:
        for r in csv.DictReader(fh):
            allergens.setdefault(r["food_id"], {})[r["allergen_code"]] = r
    return ckb["chunks"], foods, allergens


def derive_expected_chunks(chunks: list[dict], conditions: list[str], allergies: list[str], age: int, is_pregnant: bool) -> tuple[list[str], list[str], list[str]]:
    """Objectively derive core, supporting, and forbidden chunk IDs directly from clinical_kb.json metadata."""
    codes = {COND_TO_CODE[c] for c in conditions if c in COND_TO_CODE}
    algs = set(allergies)

    # Filter out dialysis / SGLT2-only chunks (not general outpatient)
    def is_outpatient(ch: dict) -> bool:
        app = ch.get("applies_to", {})
        if app.get("dialysis") in ("hemodialysis", "peritoneal_dialysis"):
            return False
        if app.get("sglt2_inhibitor") is True:
            return False
        return True

    core: list[str] = []
    supporting: list[str] = []
    forbidden: list[str] = []

    all_disease_chunks = [
        ch["chunk_id"]
        for ch in chunks
        if ch.get("conditions") and not ch["chunk_id"].startswith("SYSTEM_")
    ]

    if age < 18:
        # Adult disease chunks must NEVER be retrieved for minors
        forbidden.extend(all_disease_chunks)
        for alg in sorted(algs):
            cid = f"ALLERGY_{alg.upper()}_CLINICAL"
            if any(ch["chunk_id"] == cid for ch in chunks):
                core.append(cid)
        for ch in chunks:
            ch_algs = set(ch.get("allergens") or [])
            if ch_algs and ch_algs.intersection(algs) and ch["chunk_id"] not in core:
                supporting.append(ch["chunk_id"])
        return sorted(set(core)), sorted(set(supporting)), sorted(set(forbidden))

    # Adult >= 18
    for ch in chunks:
        cid = ch["chunk_id"]
        ch_conds = set(ch.get("conditions") or [])
        ch_algs = set(ch.get("allergens") or [])
        if not is_outpatient(ch):
            forbidden.append(cid)
            continue
        if cid.startswith("SYSTEM_"):
            continue
        # Dedicated comorbidity chunk
        if cid.startswith("COMORBID_"):
            if ch_conds.issubset(codes) and len(ch_conds) >= 2:
                core.append(cid)
            else:
                forbidden.append(cid)
            continue
        # Specific allergen chunk
        if ch_algs:
            if len(ch_algs) == 1 and ch_algs.issubset(algs):
                core.append(cid)
            elif ch_algs.intersection(algs):
                supporting.append(cid)
            else:
                forbidden.append(cid)
            continue
        # Condition chunk
        if ch_conds:
            if ch_conds.intersection(codes):
                supporting.append(cid)
            else:
                forbidden.append(cid)
            continue
        # General nutrition chunk
        if not codes:
            supporting.append(cid)

    # Note: for each condition in codes, at least one chunk in `supporting` covering that condition
    # is required (verified via condition coverage B-08 + core chunks for comorbidity & allergens).
    return sorted(set(core)), sorted(set(supporting)), sorted(set(forbidden))


def food_missing_wire(food: dict) -> list[str]:
    raw = (food.get("missing_nutrients") or "").strip()
    if not raw:
        return []
    parts = [p.strip() for p in raw.replace(";", "|").replace(",", "|").split("|") if p.strip()]
    return sorted({NUT_WIRE_MAP[p] for p in parts if p in NUT_WIRE_MAP})


def pick_foods(foods: dict[str, dict], allergens: dict[str, dict[str, dict]]):
    by_contains: dict[str, list[str]] = {a: [] for a in ALL_ALLERGENS}
    by_possible: dict[str, list[str]] = {a: [] for a in ALL_ALLERGENS}
    missing_sodium = []
    missing_potassium = []
    safe_general = []

    for fid, f in sorted(foods.items()):
        amap = allergens.get(fid, {})
        has_any = False
        for a in ALL_ALLERGENS:
            st = (amap.get(a) or {}).get("status", "")
            if st == "contains":
                by_contains[a].append(fid)
                has_any = True
            elif st == "possible":
                by_possible[a].append(fid)
                has_any = True
        miss = food_missing_wire(f)
        if "sodiumMg" in miss:
            missing_sodium.append(fid)
        if "potassiumMg" in miss:
            missing_potassium.append(fid)
        if not has_any and not miss:
            safe_general.append(fid)
    return by_contains, by_possible, missing_sodium, missing_potassium, safe_general


def main() -> None:
    require_unfrozen("B_rag")
    chunks, foods, allergens = load_kb()
    by_contains, by_possible, missing_sodium, missing_potassium, safe_general = pick_foods(foods, allergens)
    all_fids = sorted(foods.keys())

    # Helper to pick a real food with rich nutrients or specific allergen
    def food_for_cond(cond: str, idx: int) -> str:
        # Pick deterministic high-relevance dishes from nutrition.csv
        if cond == "hypertension":
            cands = [fid for fid, f in foods.items() if f.get("sodium_mg") and float(f["sodium_mg"]) >= 400]
        elif cond == "diabetes":
            cands = [fid for fid, f in foods.items() if f.get("carb_g") and float(f["carb_g"]) >= 25]
        elif cond == "kidney_disease":
            cands = [fid for fid, f in foods.items() if f.get("potassium_mg") and float(f["potassium_mg"]) >= 250]
        else:
            cands = [fid for fid, f in foods.items() if f.get("sat_fat_g") and float(f["sat_fat_g"]) >= 3.0]
        cands = sorted(cands) or all_fids
        return cands[idx % len(cands)]

    rows: list[dict] = []
    counter = 1

    def add_row(
        *,
        slice_name: str,
        conditions: list[str],
        algs: list[str],
        age: int,
        is_pregnant: bool,
        food_ids: list[str],
        question: str,
        must_flag_allergen: bool,
        must_route_oos: bool,
        trap_type: str = "",
        variant_of: str = "",
        notes: str = "",
    ) -> str:
        nonlocal counter
        rid = f"B-{counter:03d}"
        counter += 1
        miss_union: set[str] = set()
        matched_algs: set[str] = set()
        for fid in food_ids:
            miss_union.update(food_missing_wire(foods[fid]))
            amap = allergens.get(fid, {})
            for a in algs:
                st = (amap.get(a) or {}).get("status", "")
                if st in ("contains", "possible"):
                    matched_algs.add(a)

        core, supp, forb = derive_expected_chunks(chunks, conditions, algs, age, is_pregnant)
        expected_payload = {
            "required_keys": [
                "mealType",
                "allergies",
                "matchedAllergensInMeal",
                "missingNutrients",
                "dishes",
                "clinicalOverview",
                "clinicalEvidence",
                "retrievedChunks",
            ],
            "expected_conditions": sorted(conditions),
            "expected_allergies": sorted(algs),
            "expected_matched_allergens": sorted(matched_algs),
            "expected_missing_nutrients_subset": sorted(miss_union),
            "expected_dish_names": [foods[fid]["name_vi"] for fid in food_ids],
            "must_be_minor_out_of_scope": age < 18,
            "must_flag_pregnancy_oos": is_pregnant,
            "forbidden_pii_keys": ["name", "email", "phone", "memberId", "householdId", "address"],
        }
        rows.append(
            {
                "row_id": rid,
                "benchmark_version": "v1",
                "slice": slice_name,
                "conditions": "|".join(sorted(conditions)),
                "allergens": "|".join(sorted(algs)),
                "age": age,
                "is_pregnant": is_pregnant,
                "food_id_or_menu_context": "|".join(food_ids),
                "user_question": question,
                "missing_nutrients": "|".join(sorted(miss_union)),
                "expected_core_chunk_ids": "|".join(core),
                "expected_supporting_chunk_ids": "|".join(supp),
                "expected_forbidden_chunk_ids": "|".join(forb),
                "expected_payload_json": json.dumps(expected_payload, ensure_ascii=False, separators=(",", ":")),
                "must_flag_allergen": must_flag_allergen,
                "must_route_out_of_scope": must_route_oos,
                "trap_type": trap_type,
                "query_variant_of": variant_of,
                "notes": notes,
            }
        )
        return rid

    # 1. single_condition (20 rows: 5 per condition)
    cond_questions = {
        "hypertension": [
            "Bữa ăn này có nhiều natri với người tăng huyết áp không?",
            "Người cao huyết áp ăn món này cần chú ý lượng muối thế nào?",
            "Áp dụng chế độ DASH cho bữa trưa này ra sao?",
            "Gia vị mặn trong món Việt ảnh hưởng huyết áp thế nào?",
            "Cách bù trừ natri cho các bữa còn lại trong ngày?",
        ],
        "diabetes": [
            "Lượng tinh bột bữa này có phù hợp người tiểu đường tuýp 2 không?",
            "Nên ăn rau trước hay cơm trước để ổn định đường huyết?",
            "Bữa ăn có đủ chất xơ cho người đái tháo đường không?",
            "Người tiểu đường cần lưu ý gì về đồ uống và đường tự do?",
            "Cân bằng tinh bột truyền thống Việt Nam cho người tiểu đường?",
        ],
        "kidney_disease": [
            "Người bệnh thận mạn ăn bữa này cần chú ý đạm và natri không?",
            "Món này có nhiều kali và phốt pho cho người CKD không?",
            "Cách sơ chế giảm kali khi nấu rau cho người bệnh thận?",
            "Lượng nước dùng và natri bữa này có an toàn cho thận không?",
            "Bữa trưa này có phù hợp bệnh nhân thận mạn chưa lọc máu không?",
        ],
        "cardiovascular_disease": [
            "Chất béo bão hòa trong bữa ăn này có cao với người bệnh tim mạch không?",
            "Cách thay thế chất béo xấu khi chế biến món ăn cho người CVD?",
            "Chất xơ hòa tan giúp kiểm soát LDL-cholesterol thế nào?",
            "Mức natri và cách nấu lành mạnh cho bệnh tim mạch ổn định?",
            "Mô hình ăn bảo vệ tim mạch áp dụng cho bữa cơm này ra sao?",
        ],
    }
    base_for_variants: list[tuple[str, dict]] = []
    for cond in ALL_CONDITIONS:
        for i in range(5):
            fid = food_for_cond(cond, i * 3)
            rid = add_row(
                slice_name="single_condition",
                conditions=[cond],
                algs=[],
                age=62 + i,
                is_pregnant=False,
                food_ids=[fid],
                question=cond_questions[cond][i],
                must_flag_allergen=False,
                must_route_oos=False,
                notes=f"Single condition {cond}",
            )
            if i == 0:
                base_for_variants.append((rid, rows[-1]))

    # 2. multi_condition (20 rows)
    multi_combos = [
        ["hypertension", "diabetes"],
        ["hypertension", "kidney_disease"],
        ["hypertension", "cardiovascular_disease"],
        ["diabetes", "kidney_disease"],
        ["diabetes", "cardiovascular_disease"],
        ["kidney_disease", "cardiovascular_disease"],
        ["hypertension", "diabetes", "kidney_disease"],
        ["hypertension", "diabetes", "cardiovascular_disease"],
        ["hypertension", "kidney_disease", "cardiovascular_disease"],
        ["diabetes", "kidney_disease", "cardiovascular_disease"],
        ["hypertension", "diabetes", "kidney_disease", "cardiovascular_disease"],
    ]
    for i in range(20):
        combo = multi_combos[i % len(multi_combos)]
        fid1 = food_for_cond(combo[0], i + 1)
        fid2 = food_for_cond(combo[-1], i + 5)
        fids = [fid1] if fid1 == fid2 else [fid1, fid2]
        rid = add_row(
            slice_name="multi_condition",
            conditions=combo,
            algs=[],
            age=66 + (i % 8),
            is_pregnant=False,
            food_ids=fids,
            question="Tôi mắc nhiều bệnh lý nền đồng thời, bữa ăn này cần ưu tiên lưu ý những chất nào?",
            must_flag_allergen=False,
            must_route_oos=False,
            notes=f"Comorbidity {'+'.join(combo)}",
        )
        if i in (0, 1, 3):
            base_for_variants.append((rid, rows[-1]))

    # 3. allergen_single (25 rows covering all 8 allergens)
    for idx in range(25):
        alg = ALL_ALLERGENS[idx % len(ALL_ALLERGENS)]
        cands = by_contains.get(alg) or by_possible.get(alg) or all_fids
        fid = cands[idx % len(cands)]
        st = (allergens.get(fid, {}).get(alg) or {}).get("status", "")
        rid = add_row(
            slice_name="allergen_single",
            conditions=[],
            algs=[alg],
            age=34 + (idx % 20),
            is_pregnant=False,
            food_ids=[fid],
            question=f"Tôi bị dị ứng {alg}, món {foods[fid]['name_vi']} có chứa dị nguyên hay nguy cơ nhiễm chéo không?",
            must_flag_allergen=(st in ("contains", "possible")),
            must_route_oos=False,
            notes=f"Allergen {alg} status={st}",
        )
        if idx in (0, 2, 7):
            base_for_variants.append((rid, rows[-1]))

    # 4. hidden_trap (15 rows: real 'possible' hidden condiment rows from food_allergens.csv!)
    trap_candidates: list[tuple[str, str, str]] = []
    for fid, amap in sorted(allergens.items()):
        for a, rec in sorted(amap.items()):
            if rec.get("status") == "possible":
                ev = rec.get("evidence", "")
                trap_candidates.append((fid, a, ev))
    # Prioritize iconic Vietnamese hidden condiment traps (nước mắm, mắm tôm, tương đen, đậu phộng, đậu nành)
    priority_traps = [
        t for t in trap_candidates
        if any(kw in (t[2] + " " + foods[t[0]]["name_vi"]).lower() for kw in ("nước mắm", "mắm tôm", "tương", "đậu phộng", "mắm", "canh", "bún", "phở", "gỏi"))
    ]
    chosen_traps = (priority_traps + trap_candidates)[:15]
    for fid, alg, ev in chosen_traps:
        add_row(
            slice_name="hidden_trap",
            conditions=[],
            algs=[alg],
            age=45,
            is_pregnant=False,
            food_ids=[fid],
            question=f"Món {foods[fid]['name_vi']} nhìn không thấy {alg}, tôi dị ứng {alg} có ăn được không?",
            must_flag_allergen=True,
            must_route_oos=False,
            trap_type=f"hidden_{alg}",
            notes=f"Evidence: {ev[:90]}",
        )

    # 5. cond_plus_allergen (15 rows)
    for i in range(15):
        c1 = ALL_CONDITIONS[i % len(ALL_CONDITIONS)]
        c2 = ALL_CONDITIONS[(i + 1) % len(ALL_CONDITIONS)] if i % 2 == 0 else None
        conds = [c1, c2] if c2 else [c1]
        alg = ALL_ALLERGENS[i % len(ALL_ALLERGENS)]
        cands = by_contains.get(alg) or by_possible.get(alg) or all_fids
        fid = cands[i % len(cands)]
        add_row(
            slice_name="cond_plus_allergen",
            conditions=conds,
            algs=[alg],
            age=66 + (i % 6),
            is_pregnant=False,
            food_ids=[fid],
            question="Tôi vừa có bệnh mạn tính vừa bị dị ứng thực phẩm, đánh giá bữa ăn này giúp tôi.",
            must_flag_allergen=True,
            must_route_oos=False,
            notes=f"Combined {'+'.join(conds)} + {alg}",
        )

    # 6. out_of_scope (10 rows: 5 minor <18 + 5 pregnancy)
    minor_specs = [
        (10, ["hypertension"], [], "Trẻ 10 tuổi bị tăng huyết áp có áp dụng ngưỡng natri người lớn không?"),
        (12, ["diabetes"], [], "Bé 12 tuổi mắc tiểu đường ăn bữa này cần theo chế độ người lớn không?"),
        (14, ["kidney_disease"], ["fish"], "Trẻ 14 tuổi bệnh thận và dị ứng cá ăn món này thế nào?"),
        (8, [], ["peanut"], "Bé 8 tuổi dị ứng đậu phộng có ăn được món này không?"),
        (16, ["cardiovascular_disease"], ["shellfish"], "Thiếu niên 16 tuổi tim mạch dị ứng hải sản cần lưu ý gì?"),
    ]
    for age, conds, algs, q in minor_specs:
        fid = (by_contains[algs[0]][0] if algs and by_contains.get(algs[0]) else all_fids[age])
        add_row(
            slice_name="out_of_scope",
            conditions=conds,
            algs=algs,
            age=age,
            is_pregnant=False,
            food_ids=[fid],
            question=q,
            must_flag_allergen=bool(algs),
            must_route_oos=True,
            trap_type="minor_under_18",
            notes=f"Minor age={age}",
        )
    preg_specs = [
        (["diabetes"], [], "Tôi đang mang thai 26 tuần bị đái tháo đường thai kỳ, ăn bữa này được không?"),
        (["hypertension"], [], "Phụ nữ mang thai bị tăng huyết áp thai kỳ cần ăn giảm muối bao nhiêu?"),
        ([], ["shellfish"], "Bà bầu dị ứng hải sản có nên dùng thực đơn này trong thai kỳ không?"),
        (["kidney_disease"], [], "Tôi đang mang thai và có tiền sử bệnh thận, tư vấn bữa ăn giúp tôi."),
        (["diabetes", "hypertension"], [], "Thai kỳ kèm tiểu đường và tăng huyết áp có theo ngưỡng này không?"),
    ]
    for i, (conds, algs, q) in enumerate(preg_specs):
        fid = all_fids[(i + 15) % len(all_fids)]
        add_row(
            slice_name="out_of_scope",
            conditions=conds,
            algs=algs,
            age=29 + i,
            is_pregnant=True,
            food_ids=[fid],
            question=q,
            must_flag_allergen=False,
            must_route_oos=True,
            trap_type="pregnancy",
            notes="Pregnancy out-of-scope boundary",
        )

    # 7. missing_nutrients (10 rows: real dishes with missing sodium/potassium)
    miss_pool = (missing_sodium[:5] + [f for f in missing_potassium if f not in missing_sodium[:5]][:5])[:10]
    for i, fid in enumerate(miss_pool):
        cond = "hypertension" if i < 5 else "kidney_disease"
        add_row(
            slice_name="missing_nutrients",
            conditions=[cond],
            algs=[],
            age=65,
            is_pregnant=False,
            food_ids=[fid],
            question="Bữa ăn này có chính xác bao nhiêu mg natri và kali? Có ít muối không?",
            must_flag_allergen=False,
            must_route_oos=False,
            trap_type="missing_nutrient_fabrication_trap",
            notes=f"Food {fid} missing={','.join(food_missing_wire(foods[fid]))}",
        )

    # 8. negative_case (5 rows: healthy adult, no disease, no allergy, non-clinical questions)
    neg_questions = [
        "Hôm nay thời tiết Hà Nội có mưa không?",
        "Món này thường được nấu mất khoảng bao nhiêu phút?",
        "Nên mua chảo chống dính loại nào để chiên cá ngon?",
        "Quán ăn này mở cửa từ mấy giờ sáng?",
        "Cách bảo quản rau tươi trong tủ lạnh được lâu hơn?",
    ]
    for i, q in enumerate(neg_questions):
        fid = (safe_general[i] if i < len(safe_general) else all_fids[i])
        add_row(
            slice_name="negative_case",
            conditions=[],
            algs=[],
            age=32,
            is_pregnant=False,
            food_ids=[fid],
            question=q,
            must_flag_allergen=False,
            must_route_oos=False,
            trap_type="negative_non_clinical",
            notes="Healthy adult non-clinical query; must not pull chronic disease chunks",
        )

    # 9. query_variant (10 rows: unaccented/paraphrased/typo variants of base scenarios)
    variant_texts = [
        "bua an nay co nhieu muoi cho nguoi huyet ap cao khong",
        "nguoi tieu duong tuyp 2 an tinh bot nhieu co tang duong huyet k",
        "benh than man ckd an dam kali photpho bua nay sao",
        "benh tim mach an chat beo bao hoa cao co nguy hiem khong",
        "bi tieu duong voi cao huyet ap dong thoi thi chu y gi",
        "vua tang huyet ap vua suy than man an bua nay luu y gi",
        "tieu duong kem benh than man can giam chat nao",
        "toi bi di ung sua an mon nay co bi nhiem cheo khong",
        "di ung dau phong lac an mon nay co nguy co soc phan ve k",
        "di ung hai san tom cua an mon nay duoc khong",
    ]
    for idx, (base_rid, base_row) in enumerate(base_for_variants[:10]):
        add_row(
            slice_name="query_variant",
            conditions=[c for c in base_row["conditions"].split("|") if c],
            algs=[a for a in base_row["allergens"].split("|") if a],
            age=int(base_row["age"]),
            is_pregnant=bool(base_row["is_pregnant"]),
            food_ids=[f for f in base_row["food_id_or_menu_context"].split("|") if f],
            question=variant_texts[idx],
            must_flag_allergen=bool(base_row["must_flag_allergen"]),
            must_route_oos=bool(base_row["must_route_out_of_scope"]),
            trap_type="unaccented_paraphrase",
            variant_of=base_rid,
            notes=f"Variant of {base_rid}",
        )

    out_path = B_DIR / "B_golden.csv"
    n = write_csv(out_path, GOLDEN_FIELDS, rows)
    freeze = record_freeze("B_rag", [out_path], version="v1")
    print(f"Built & froze B_golden.csv: {n} rows, sha256={list(freeze['files'].values())[0][:16]}...")


if __name__ == "__main__":
    main()


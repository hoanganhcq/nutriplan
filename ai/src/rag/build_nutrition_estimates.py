"""Generate display-only nutrition estimates from the two public NIN tables."""

import argparse
import hashlib
import json
import math
import re
import statistics
import unicodedata
from collections import Counter
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3] / "data/knowledge_base/vietfood"
COMPONENTS = {
    "protein_g": ("protein", "g"),
    "fat_g": ("total-lipid-fat", "g"),
    "sat_fat_g": ("fatty-acids-total-saturated", "g"),
    "carb_g": ("carbohydrate-by-difference", "g"),
    "sugar_g": ("sugars-total", "g"),
    "added_sugar_g": ("sugars-added", "g"),
    "fiber_g": ("fibre-total-dietary", "g"),
    "sodium_mg": ("na", "mg"),
    "potassium_mg": ("k", "mg"),
    "phosphorus_mg": ("p", "mg"),
}
DISH_COMPONENTS = {
    "protein_g": ({"chat-dam"}, "g"),
    "fat_g": ({"chat-beo", "lipid"}, "g"),
    "carb_g": ({"chat-bot-duong", "carbohydrate", "carbglucid"}, "g"),
    "sodium_mg": ({"natri"}, "mg"),
    "potassium_mg": ({"kali", "potassium"}, "mg"),
    "fiber_g": ({"xo", "chat-xo"}, "g"),
}
PARENT_NUTRIENT = {"sugar_g": "carb_g", "fiber_g": "carb_g", "sat_fat_g": "fat_g"}
DISH_VARIANTS = {
    "15006": ("bánh chưng cỡ vừa",),
    "15010": ("bánh cuốn thịt",),
    "15024": ("bánh mỳ pate",),
    "15035": ("bún cua thập cẩm",),
    "15036": ("bún đậu mắm tôm",),
    "15056": ("cơm rang thập cẩm",),
    "15057": ("gà tần thuốc bắc",),
    "15058": ("miến lươn nước",),
    "15059": ("miến ngan nước",),
    "15061": ("mỳ xào thập cẩm",),
    "15063": ("nem rán chả giò chiên",),
    "15065": ("phở bò chín bình dân", "phở bò chín 24h"),
    "15066": ("phở bò tái bình dân", "phở bò tái 24h"),
    "15067": ("phở gà bình dân", "phở gà 24h"),
}
MATCHED_DISH_NUTRIENTS = {"4083002": {"fat_g"}}
SAME_CUT_SATURATED_FAT = {"7086": "7018002"}
PICKLED_EGGPLANT_PORTION = (
    "VPF-000200", 55,
    "/storage/app/uploads/public/2026/12/04/screenshot_93_db457bbc4852775b5e6e60ff733005b7.webp",
)


def normalize(name):
    text = unicodedata.normalize("NFKD", name.casefold().replace("đ", "d"))
    return " ".join(re.findall("[a-z0-9]+", text.encode("ascii", "ignore").decode()))


def read(path):
    return json.loads(path.read_text(encoding="utf-8"))


def value(rows, keys, unit, amount_field, unit_field):
    values = {
        row[amount_field]
        for row in rows
        if row.get("key") in keys
        and row.get(unit_field) == unit
        and isinstance(row.get(amount_field), (int, float))
        and math.isfinite(row[amount_field])
        and row[amount_field] >= 0
    }
    return next(iter(values)) if len(values) == 1 else None


def composition(record, metric):
    code, unit = COMPONENTS[metric]
    return value(record["nutrition"], {code}, unit, "value", "unit")


def preparation(name):
    name = normalize(name)
    if name.startswith(("ca phao muoi", "dua cai be", "kieu muoi")):
        return "pickled"
    for token, state in (
        ("muoi", "pickled"),
        ("kho", "dry"),
        ("chien", "fried"),
        ("ran", "fried"),
        ("luoc", "boiled"),
        ("hap", "steamed"),
        ("nuong", "grilled"),
        ("rang", "roasted"),
        ("tuoi", "fresh"),
        ("song", "fresh"),
    ):
        if token in name.split():
            return state
    return "as_named"


def food_group(record):
    name = normalize(record["name_vi"])
    category = normalize(record["category"])
    if category == "thuc an truyen thong":
        return None
    if category == "thuy san va san pham che bien":
        family = name.split()[0]
        if family not in {"ca", "tom", "muc", "oc", "cua", "ngao", "trai", "hen", "so"}:
            return None
    elif category == "thit va san pham che bien":
        family = next(
            (word for word in ("lon", "ga", "vit", "bo") if word in name.split()), None
        )
        if not family:
            return None
    elif category == "sua va san pham che bien":
        family = "yogurt" if name.startswith("sua chua") else name
    elif category == "ngu coc va san pham che bien":
        family = next(
            (
                part
                for part in (
                    "banh bao",
                    "banh my",
                    "banh mi",
                    "bun",
                    "banh pho",
                    "xoi",
                    "gao",
                    "ngo",
                )
                if name.startswith(part + " ") or name == part
            ),
            None,
        )
        if not family:
            return None
        if family == "banh my":
            family = "banh mi"
    elif category == "hat qua giau dam beo va san pham che bien":
        family = next(
            (
                part
                for part in (
                    "lac",
                    "hat dieu",
                    "hat huong duong",
                    "hat hanh nhan",
                    "hat oc cho",
                    "dau phu",
                )
                if name.startswith(part + " ") or name == part
            ),
            None,
        )
        if not family:
            return None
    elif category == "do ngot duong banh mut keo":
        if not name.startswith(("banh bong lan", "banh trung", "banh chocopie")):
            return None
        family = "sponge_cake"
    elif category == "qua chin":
        family = "fatty_fruit" if name.startswith(("qua bo", "sau rieng")) else "fruit"
    elif category == "rau qua cu dung lam rau":
        family = "mushroom" if name.startswith("nam ") else "vegetable"
    else:
        return None
    return category, family, preparation(name)


def evidence(method, source, observations):
    values = list(observations.values())
    return {
        "value": round(statistics.fmean(values), 3),
        "method": method,
        "sourceId": source,
        "samples": [
            {"code": key, "value": round(val, 3)}
            for key, val in sorted(observations.items())
        ],
    }


def plausible(metric, amount, values):
    parent = values.get(PARENT_NUTRIENT.get(metric))
    return amount >= 0 and (parent is None or amount <= parent)


def assume_no_added_ingredients(food):
    name = normalize(food["name_vi"])
    category = normalize(food["category"])
    state = preparation(food["name_vi"])
    if category in {"qua chin", "rau qua cu dung lam rau"}:
        return state in {"boiled", "fresh"} or name in {"nam kim cham", "dua luoi"}
    if category in {"thit va san pham che bien", "thuy san va san pham che bien"}:
        return state in {"boiled", "steamed"} and not any(
            word in name for word in ("cha ", "vuot", "nhoi")
        )
    return name in {
        "com trang chin gao hat dai",
        "sua bo tuoi",
        "sua chua dac khong duong",
        "nuoc cam tuoi",
        "nuoc dua non tuoi",
        "nuoc mia",
    }


def dish_observations(food, metric, rows, codes):
    target = " ".join(re.findall(r"\w+", food["name_vi"].casefold()))
    reference = food["nutrition"]["values"]["energy_kcal"]
    names = {target, *DISH_VARIANTS.get(food["nutrition"]["record_id"], ())}
    keys, unit = DISH_COMPONENTS[metric]
    observations = {}
    for row in rows:
        name = " ".join(re.findall(r"\w+", row["name_vi"].casefold()))
        name = re.sub(r" \d+ (cái|viên|miếng)$", "", name)
        if codes[row["code"]] != 1 or name not in names:
            continue
        nutrients = row["nutritional_components"]
        energy = value(nutrients, {"nang-luong"}, "Kcal", "amount", "unit_name")
        measured = value(nutrients, keys, unit, "amount", "unit_name")
        if (
            measured is not None
            and energy
            and energy == row["total_energy"]
            and reference
        ):
            observations[row["code"]] = measured / energy * reference
    return observations


def build(catalog, composition_rows, dish_rows):
    known = {row["code"]: row for row in composition_rows if row["code"]}
    if len(known) != len(composition_rows):
        raise ValueError("Duplicate or missing NIN composition codes")
    counts = Counter(row["code"] for row in dish_rows)
    pickle_code, pickle_grams, pickle_image = PICKLED_EGGPLANT_PORTION
    pickle_record = next(
        (row for row in dish_rows if row["code"] == pickle_code and row["image"] == pickle_image),
        None,
    )
    estimates = {}
    for food in catalog["foods"]:
        nutrition = food["nutrition"]
        original = nutrition["values"]
        if original["energy_kcal"] is None:
            continue
        target = (
            known.get(nutrition["record_id"])
            if nutrition["source_id"] == "NIN_FOOD"
            else None
        )
        if target:
            target_hash = hashlib.sha256(
                json.dumps(target, ensure_ascii=False, sort_keys=True).encode()
            ).hexdigest()
            if target_hash != nutrition["source_record_sha256"]:
                raise ValueError(
                    f"Review changed composition row {target['code']} before building"
                )
        group = food_group(target) if target else None
        peers = [
            row
            for row in composition_rows
            if group is not None
            and row["code"] != target["code"]
            and food_group(row) == group
            and row["energy"] is not None
            and 0.4 * original["energy_kcal"]
            <= row["energy"]
            <= 2.5 * original["energy_kcal"]
        ]
        enriched = {}
        if target and target["code"] == "4114" and original["sodium_mg"] is None:
            if pickle_record and counts[pickle_code] == 1:
                sodium = value(
                    pickle_record["nutritional_components"], {"natri"}, "mg", "amount", "unit_name"
                )
                if sodium is not None:
                    enriched["sodium_mg"] = evidence(
                        "related_dish_portion", "NIN_DISH", {pickle_code: sodium * 100 / pickle_grams}
                    ) | {"sourceUrl": "https://viendinhduong.vn" + pickle_image}
        related = known.get(SAME_CUT_SATURATED_FAT.get(nutrition["record_id"]))
        if related and original["sat_fat_g"] is None and original["fat_g"] is not None:
            fat = composition(related, "fat_g")
            saturated = composition(related, "sat_fat_g")
            if fat and saturated is not None and saturated <= fat:
                enriched["sat_fat_g"] = evidence(
                    "same_cut_fat_ratio", "NIN_FOOD",
                    {related["code"]: saturated / fat * original["fat_g"]},
                )
        if assume_no_added_ingredients(food):
            if original["added_sugar_g"] is None:
                enriched["added_sugar_g"] = {
                    "value": 0,
                    "method": "plain_food_assumption",
                    "sourceId": nutrition["source_id"],
                    "samples": [],
                }
            if original["fiber_g"] is None and normalize(food["category"]) in {
                "thit va san pham che bien",
                "thuy san va san pham che bien",
                "sua va san pham che bien",
            }:
                enriched["fiber_g"] = {
                    "value": 0,
                    "method": "plain_food_assumption",
                    "sourceId": nutrition["source_id"],
                    "samples": [],
                }
        for metric, amount in original.items():
            if (
                amount is not None
                or metric in {"added_sugar_g", "energy_kcal"}
                or metric in enriched
            ):
                continue
            if target and metric in MATCHED_DISH_NUTRIENTS.get(target["code"], ()):
                matched = {
                    key: amount
                    for key, amount in dish_observations(food, metric, dish_rows, counts).items()
                    if plausible(metric, amount, original)
                }
                if matched:
                    enriched[metric] = evidence("dish_energy_ratio_mean", "NIN_DISH", matched)
                    continue
            candidates = {}
            for peer in peers:
                measured = composition(peer, metric)
                if measured is not None and plausible(metric, measured, original):
                    candidates[peer["code"]] = measured
            if len(candidates) >= 3:
                enriched[metric] = evidence("similar_food_mean", "NIN_FOOD", candidates)
            elif metric in DISH_COMPONENTS and target and target["code"].startswith("15"):
                candidates = dish_observations(food, metric, dish_rows, counts)
                candidates = {
                    k: v
                    for k, v in candidates.items()
                    if plausible(metric, v, original)
                }
                if candidates:
                    enriched[metric] = evidence(
                        "dish_energy_ratio_mean", "NIN_DISH", candidates
                    )
        if enriched:
            estimates[food["food_id"]] = enriched
    return estimates


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "composition", type=Path, help="JSON list from the NIN 100 g composition feed"
    )
    parser.add_argument("dishes", type=Path, help="JSON list from the NIN dish feed")
    parser.add_argument(
        "--checked-on", required=True, help="Date the feeds were retrieved"
    )
    args = parser.parse_args()
    from vietfood_kb import load_nutrition_csv

    foods = load_nutrition_csv(ROOT / "data/nutrition.csv")
    composition_rows, dish_rows = read(args.composition), read(args.dishes)
    estimates = build(foods, composition_rows, dish_rows)
    display_counts = Counter()
    for food in foods["foods"]:
        display_counts.update(
            {
                key
                for key, amount in food["nutrition"]["values"].items()
                if amount is not None
            }
            | estimates.get(food["food_id"], {}).keys()
        )
    document = {
        "basis_g": 100,
        "checked_on": args.checked_on,
        "composition_rows_checked": len(composition_rows),
        "dish_rows_checked": len(dish_rows),
        "estimated_values_by_nutrient": dict(
            sorted(
                Counter(
                    nutrient for food in estimates.values() for nutrient in food
                ).items()
            )
        ),
        "display_coverage_by_nutrient": dict(sorted(display_counts.items())),
        "sources": {
            "NIN_FOOD": "https://viendinhduong.vn/vi/cong-cu-va-tien-ich/gia-tri-dinh-duong-thuc-pham",
            "NIN_DISH": "https://viendinhduong.vn/vi/cong-cu-va-tien-ich/gia-tri-dinh-duong-mon-an",
            "USDA_FDC": "https://fdc.nal.usda.gov/",
        },
        "foods": estimates,
    }
    destination = ROOT / "data/nutrition_estimates.json"
    destination.write_text(
        json.dumps(document, ensure_ascii=False, indent=2) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()

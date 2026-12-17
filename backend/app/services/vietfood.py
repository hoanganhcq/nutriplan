import json
import logging
import os
import time
from collections import defaultdict
from functools import lru_cache
from hashlib import sha256
from importlib.util import find_spec, module_from_spec, spec_from_file_location
from pathlib import Path
from threading import Lock

from app.core.exceptions import AppException
from app.repositories import dish_repository

ROOT = Path(__file__).resolve().parents[3]
AI = ROOT / "ai"
MODEL_DIR = AI / "models/vietfood"
KB_DIR = ROOT / "data/knowledge_base/vietfood"
LOCK = Lock()
_KB_LOCK = Lock()
_KB_WATCHED_FILES = (
    "data/clinical_kb.json",
    "data/nutrition_advice.json",
    "data/meal_advice_kb.json",
    "data/sources.json",
    "data/nutrition.csv",
    "data/ingredient_base_composition.json",
    "data/nutrition_vietnamese_reference.json",
    "data/food_allergens.csv",
    "data/food_attributes.json",
    "data/model_mapping.json",
    "data/reference_recipes.json",
)
_LOADED_KB_SIG: tuple | None = None
_LOADED_KB_REV: str = ""
_LAST_STAT_AT: float = 0.0
_STAT_TTL_S: float = 0.25
logger = logging.getLogger(__name__)
_ready = False


def kb_signature() -> tuple:
    """Fast mtime+size signature of KB files for instant cache invalidation."""
    sig = []
    for rel in _KB_WATCHED_FILES:
        path = KB_DIR / rel
        try:
            st = os.stat(path)
            sig.append((st.st_mtime_ns, st.st_size))
        except OSError:
            sig.append((0, 0))
    return tuple(sig)


def _sync_kb_freshness() -> str:
    global _LOADED_KB_SIG, _LOADED_KB_REV, _LAST_STAT_AT
    now = time.monotonic()
    if _LOADED_KB_REV and (now - _LAST_STAT_AT) < _STAT_TTL_S:
        return _LOADED_KB_REV
    sig = kb_signature()
    _LAST_STAT_AT = now
    if sig == _LOADED_KB_SIG and _LOADED_KB_REV:
        return _LOADED_KB_REV
    with _KB_LOCK:
        if sig == _LOADED_KB_SIG and _LOADED_KB_REV:
            return _LOADED_KB_REV
        prev = _LOADED_KB_SIG
        _LOADED_KB_SIG = sig
        _LOADED_KB_REV = sha256(repr(sig).encode()).hexdigest()[:16]
        if prev is not None:
            _clear_kb_caches()
        return _LOADED_KB_REV


def _clear_kb_caches():
    _catalog_cached.cache_clear()
    _allergen_evidence_map.cache_clear()
    supported_dish_labels.cache_clear()
    reference_recipes.cache_clear()
    _retrieve_rag_chunks_cached.cache_clear()
    try:
        from app.services import llm_providers, local_explanation

        llm_providers.clear_cache()
        local_explanation.clear_cache()
    except Exception:
        pass


def reload_kb() -> str:
    """Force reload of all in-memory KB, RAG, and LLM caches."""
    global _LOADED_KB_SIG, _LOADED_KB_REV, _LAST_STAT_AT
    with _KB_LOCK:
        _LOADED_KB_SIG = None
        _LOADED_KB_REV = ""
        _LAST_STAT_AT = 0.0
        _clear_kb_caches()
    return _sync_kb_freshness()


def kb_revision() -> str:
    return _sync_kb_freshness()


def _load_module(name, path):
    spec = spec_from_file_location(name, path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@lru_cache(maxsize=1)
def _catalog_cached(_kb_rev: str):
    tools = _load_module("vietfood_kb", AI / "src/rag/vietfood_kb.py")
    kb = tools.load_kb(KB_DIR)
    tools.validate(kb)
    tools._build_clinical_index(kb)
    foods = {food["food_id"]: food for food in kb["food"]["foods"]}
    sources = {source["source_id"]: source for source in kb["sources"]["sources"]}
    return tools, kb, foods, sources


def _catalog():
    return _catalog_cached(_sync_kb_freshness())


_catalog.cache_clear = _catalog_cached.cache_clear


def _import_food(db, food, sources, *, refresh_nutrition=False):
    source = sources[food["nutrition"]["source_id"]]
    return dish_repository.import_vietfood(
        db,
        food,
        source,
        refresh_nutrition=refresh_nutrition,
        attributes=food_attributes(food["food_id"]),
    )


def import_catalog(db):
    _, _, foods, sources = _catalog()
    for food in foods.values():
        _import_food(db, food, sources, refresh_nutrition=True)
    for food_id, recipe in reference_recipes().items():
        dish_repository.import_reference_recipe(db, food_id, recipe)
    return len(foods)


def allergen_statuses(food_id):
    if not food_id or not (KB_DIR / "data/food_allergens.csv").is_file():
        return {}
    _, kb, _, _ = _catalog()
    return kb["allergens"].get(food_id, {})


@lru_cache(maxsize=1)
def _allergen_evidence_map():
    import csv

    path = KB_DIR / "data/food_allergens.csv"
    if not path.is_file():
        return {}
    mapping = defaultdict(dict)
    with path.open(encoding="utf-8-sig", newline="") as stream:
        for row in csv.DictReader(stream):
            if row.get("status") in {"contains", "possible"} and row.get("evidence"):
                mapping[row["food_id"]][row["allergen_code"]] = row["evidence"].strip()
    return dict(mapping)


def allergen_evidence(food_id):
    if not food_id:
        return {}
    _sync_kb_freshness()
    return _allergen_evidence_map().get(food_id, {})


def nutrition_values(food_id):
    if not food_id:
        return None
    _, _, foods, _ = _catalog()
    food = foods.get(food_id)
    return food["nutrition"]["values"] if food else None


def catalog_record(food_id):
    if not food_id:
        return None, {}
    _, kb, foods, _ = _catalog()
    return foods.get(food_id), kb["nutrients"]


def food_attributes(food_id):
    if not food_id:
        return {}
    return _catalog()[1]["attributes"].get(food_id, {})


@lru_cache(maxsize=1)
def supported_dish_labels() -> tuple[str, ...]:
    """Return the Vietnamese dish class labels recognized by the VietFood model."""
    _, kb, _, _ = _catalog()
    return tuple(
        entry["name_vi"]
        for entry in kb["mapping"]["entries"]
        if entry.get("supported_output", False)
    )


CLINICAL_CODE_MAP = {
    "hypertension": "HTN",
    "htn": "HTN",
    "diabetes": "T2DM",
    "t2d": "T2DM",
    "t2dm": "T2DM",
    "kidney_disease": "CKD",
    "ckd": "CKD",
    "cardiovascular_disease": "CVD",
    "cvd": "CVD",
}


@lru_cache(maxsize=256)
def _retrieve_rag_chunks_cached(
    kb_rev: str,
    conditions: tuple[str, ...],
    allergies: tuple[str, ...],
    age_years: int = 30,
    query: str = "",
    limit: int = 6,
) -> tuple[dict, ...]:
    """Fast in-memory RAG lookup across conditions, general diet & 8 allergens."""
    tools, kb, _, sources = _catalog_cached(kb_rev)
    index = tools._build_clinical_index(kb)
    mapped_conds = frozenset(
        CLINICAL_CODE_MAP[c] for c in conditions if c in CLINICAL_CODE_MAP
    )
    wanted_allergies = frozenset(allergies)
    if age_years < 18 and not wanted_allergies:
        return ()

    candidate_ids: set[int] = set()
    if age_years >= 18:
        for cond in mapped_conds:
            candidate_ids.update(index["by_cond"].get(cond, ()))
        if not mapped_conds:
            candidate_ids.update(index.get("by_general", ()))
    for alg in wanted_allergies:
        candidate_ids.update(index["by_allergen"].get(alg, ()))
    if not candidate_ids:
        return ()

    q_tokens = frozenset(tools.norm(query).split()) if query else frozenset()
    idf = index.get("idf") or {}
    q_weights = {t: idf.get(t, 1.0) for t in q_tokens}
    denom = max(1.0, sum(q_weights.values()))
    scored = []
    for idx in sorted(candidate_ids):
        entry = index["entries"][idx]
        chunk = entry["chunk"]
        allergens = chunk.get("allergens", [])
        if (chunk["conditions"] or not allergens) and age_years < 18:
            continue
        if entry.get("is_comorbidity") and not entry["conds_set"].issubset(
            mapped_conds
        ):
            continue
        # Exclude dialysis or SGLT2-only chunks for general outpatient guidance
        applies = chunk.get("applies_to", {})
        if applies.get("dialysis") in ("hemodialysis", "peritoneal_dialysis"):
            continue
        if applies.get("sglt2_inhibitor") is True:
            continue
        spec_bonus = 0.0
        if entry.get("is_comorbidity"):
            spec_bonus += 0.35
        elif allergens and len(allergens) == 1 and allergens[0] in wanted_allergies:
            spec_bonus += 0.30
        elif allergens and wanted_allergies.intersection(allergens):
            spec_bonus += 0.15
        overlap = (
            sum(w for t, w in q_weights.items() if t in entry["tokens"]) / denom
            if q_weights
            else 0.0
        )
        src = sources[chunk["source_id"]]
        scored.append(
            {
                "chunkId": chunk["chunk_id"],
                "topic": chunk["topic"],
                "text": chunk["text_vi"],
                "conditions": chunk["conditions"],
                "allergens": allergens,
                "source": {
                    "title": src["title"],
                    "url": src["url"] or "",
                    "locator": chunk["locator"],
                },
                "score": round(overlap + spec_bonus, 4),
            }
        )

    ranked = sorted(scored, key=lambda item: (-item["score"], item["chunkId"]))
    selected = []
    for r in ranked:
        if len(r["conditions"]) >= 2 and r not in selected:
            selected.append(r)
    for cond in sorted(mapped_conds):
        best = next(
            (
                r
                for r in ranked
                if cond in r["conditions"] and len(r["conditions"]) == 1
            ),
            None,
        ) or next((r for r in ranked if cond in r["conditions"]), None)
        if best and best not in selected:
            selected.append(best)
    for alg in sorted(wanted_allergies):
        best = next(
            (r for r in ranked if r["allergens"] == [alg]),
            None,
        ) or next((r for r in ranked if alg in r["allergens"]), None)
        if best and best not in selected:
            selected.append(best)
    for r in ranked:
        if r not in selected:
            selected.append(r)
    cap = max(limit, len(mapped_conds) + len(wanted_allergies))
    return tuple(selected[:cap])


def retrieve_rag_chunks(
    conditions: tuple[str, ...],
    allergies: tuple[str, ...],
    age_years: int = 30,
    query: str = "",
    limit: int = 6,
) -> tuple[dict, ...]:
    """Fresh, low-latency RAG retrieval automatically invalidated on KB edits."""
    kb_rev = _sync_kb_freshness()
    return _retrieve_rag_chunks_cached(
        kb_rev, conditions, allergies, age_years, query, limit
    )


retrieve_rag_chunks.cache_clear = _retrieve_rag_chunks_cached.cache_clear


def _assets_present():
    return (
        all(
            find_spec(name) is not None
            for name in (
                "torch",
                "torchvision",
                "ultralytics",
                "PIL",
                "jsonschema",
            )
        )
        and all(
            path.is_file()
            for path in (
                MODEL_DIR / "models/food_detector.pt",
                MODEL_DIR / "models/portion_foodcnn_v2.pt",
            )
        )
        and any(
            (KB_DIR / "data" / name).is_file()
            for name in ("nutrition.csv", "food_kb.json")
        )
    )


def available():
    """Readiness is set only after weights, KB and a real inference load."""
    return _ready


def initialize():
    global _ready
    with LOCK:
        if _ready:
            return True
        if not _assets_present():
            logger.warning("VietFood assets or libraries missing")
            return False
        try:
            from PIL import Image

            _catalog()
            _model().predict(Image.new("RGB", (640, 640), "white"))
        except Exception:
            logger.exception("Could not initialize VietFood")
            return False
        _ready = True
        logger.info("VietFood ready on CPU; portion estimates require user review")
        return True


@lru_cache(maxsize=1)
def _model():
    # The checkpoints are local; inference must not download or install assets.
    os.environ["YOLO_OFFLINE"] = "true"
    os.environ["YOLO_AUTOINSTALL"] = "false"
    config_dir = ROOT / ".dev-logs/ultralytics"
    config_dir.mkdir(parents=True, exist_ok=True)
    os.environ["YOLO_CONFIG_DIR"] = str(config_dir)
    from ultralytics import settings as yolo_settings

    yolo_settings.update({"sync": False})
    return _adapter().FoodAdapter(MODEL_DIR, device="cpu")


@lru_cache(maxsize=1)
def _adapter():
    return _load_module("vietfood_adapter", AI / "src/vision/vietfood_adapter.py")


def recognize_remote(db, images):
    from jsonschema import ValidationError

    from app.services import vision_service

    if not 1 <= len(images) <= 5:
        raise AppException(
            "VALIDATION_ERROR", "VietFood accepts 1 to 5 images per meal", 422
        )
    all_suggestions = []
    all_warnings = []
    for image_index, img in enumerate(images):
        prediction = vision_service.request_prediction([img])
        if isinstance(prediction, dict) and "schema_version" not in prediction:
            detections, warnings = vision_service.validated_detections(prediction, 1)
            if any("vietfoodClassId" not in item for item in detections):
                raise AppException(
                    "VISION_UNAVAILABLE", "VietFood class IDs are required", 502
                )
            for d in detections:
                d["imageIndex"] = image_index
            all_suggestions.extend(http_suggestions(db, detections))
            all_warnings.extend(warnings)
            continue
        try:
            _adapter().validate_output(prediction)
            sugs, warns = _suggestions(db, prediction, image_index=image_index)
            all_suggestions.extend(sugs)
            all_warnings.extend(warns)
        except (ValueError, ValidationError) as exc:
            raise AppException(
                "VISION_UNAVAILABLE", "Vision response is invalid", 502
            ) from exc
    return all_suggestions, list(dict.fromkeys(all_warnings))


def recognize(db, images):
    if not 1 <= len(images) <= 5:
        raise AppException(
            "VALIDATION_ERROR", "VietFood accepts 1 to 5 images per meal", 422
        )
    if not available() and not initialize():
        raise AppException(
            "VISION_UNAVAILABLE", "VietFood assets or libraries missing", 503
        )

    from PIL import Image, UnidentifiedImageError

    predictions = []
    with LOCK:
        try:
            model = _model()
        except Exception as exc:
            logger.exception("Could not initialize VietFood")
            raise AppException(
                "VISION_UNAVAILABLE", "Could not initialize VietFood", 503
            ) from exc
        for image_index, (_, content) in enumerate(images):
            try:
                predictions.append((image_index, model.predict(content)))
            except (
                UnidentifiedImageError,
                Image.DecompressionBombError,
                OSError,
                ValueError,
            ) as exc:
                raise AppException(
                    "INVALID_IMAGE", "Invalid image for VietFood", 422
                ) from exc
            except Exception as exc:
                logger.exception("VietFood inference failed")
                raise AppException(
                    "VISION_UNAVAILABLE", "VietFood inference failed", 503
                ) from exc

    all_suggestions = []
    all_warnings = []
    for image_index, prediction in predictions:
        sugs, warns = _suggestions(db, prediction, image_index=image_index)
        all_suggestions.extend(sugs)
        all_warnings.extend(warns)
    return all_suggestions, list(dict.fromkeys(all_warnings))


def _suggestions(db, prediction, *, image_index=0):
    tools, kb, foods, sources = _catalog()
    labels = {
        entry["model_label"]: entry["name_vi"] for entry in kb["mapping"]["entries"]
    }
    detections = {row["detection_id"]: row for row in prediction["detections"]}
    candidates = tools.adapter_candidates(kb, prediction)
    food_ids = {food_id for row in candidates for food_id in row["candidate_food_ids"]}
    dish_ids = {
        food_id: _import_food(db, foods[food_id], sources)
        for food_id in sorted(food_ids)
    }
    recipes = reference_recipes()
    suggestions = []
    for row in candidates:
        detection = detections[row["detection_id"]]
        variants = sorted(
            row["candidate_food_ids"],
            key=lambda food_id: (
                foods[food_id]["nutrition"]["values"]["energy_kcal"] is None
                and recipes.get(food_id, {}).get("values", {}).get("energy_kcal")
                is None
            ),
        )
        suggestions.append(
            {
                "name": labels[row["model_label"]],
                "confidence": detection["confidence"],
                "class_id": detection["dataset_class_id"],
                "grams": row["suggested_mass_g"],
                "estimatedCount": int(row["suggested_mass_g"] is not None),
                "regions": [
                    {
                        "imageIndex": image_index,
                        "bbox": _adapter().normalized_bbox(
                            detection["bbox_xyxy"], prediction["image"]
                        ),
                    }
                ],
                "dishes": [
                    {
                        "dishId": dish_ids[food_id],
                        "name": foods[food_id]["name_vi"],
                        **(
                            {"referencePortion": True}
                            if food_attributes(food_id).get("entity_type") == "RECIPE"
                            else {}
                        ),
                    }
                    for food_id in variants
                ],
            }
        )
    warnings = [
        warning
        for warning in prediction["warnings"]
        if warning != "KB_MAPPING_UNRESOLVED"
        or any(not item["dishes"] for item in suggestions)
    ]
    return suggestions, warnings


@lru_cache(maxsize=1)
def _reference_recipes_cached(_kb_rev: str):
    return json.loads(
        (KB_DIR / "data/reference_recipes.json").read_text(encoding="utf-8")
    )


def reference_recipes():
    return _reference_recipes_cached(_sync_kb_freshness())


reference_recipes.cache_clear = _reference_recipes_cached.cache_clear


def estimate_region(content, bbox):
    with LOCK:
        try:
            model = _model()
        except Exception as exc:
            logger.exception("Could not initialize VietFood for portion estimation")
            raise AppException(
                "VISION_UNAVAILABLE", "Portion model unavailable", 503
            ) from exc

        from PIL import Image, UnidentifiedImageError

        try:
            grams = model.estimate_region(content, bbox)
        except (
            UnidentifiedImageError,
            Image.DecompressionBombError,
            OSError,
            ValueError,
        ) as exc:
            raise AppException(
                "INVALID_IMAGE", "Invalid image for VietFood", 422
            ) from exc
        except RuntimeError as exc:
            logger.exception("VietFood portion estimation failed")
            raise AppException(
                "VISION_UNAVAILABLE", "Portion model unavailable", 503
            ) from exc

    return round(grams, 2) if grams is not None and 0.01 <= grams <= 10000 else None


def group_suggestions(candidates, scores, labels, foods, dish_ids, regions=None):
    groups = defaultdict(list)
    for row in candidates:
        groups[row["model_label"]].append(row)
    suggestions = []
    for label, rows in groups.items():
        masses = [
            row["suggested_mass_g"]
            for row in rows
            if row["suggested_mass_g"] is not None
        ]
        food_ids = dict.fromkeys(
            food_id for row in rows for food_id in row["candidate_food_ids"]
        )
        suggestions.append(
            {
                "name": labels[label],
                "confidence": max(scores[row["detection_id"]] for row in rows),
                "grams": round(sum(masses), 2) if masses else None,
                "detectionCount": len(rows),
                "estimatedCount": len(masses),
                "regions": [
                    regions[row["detection_id"]]
                    for row in rows
                    if row["detection_id"] in regions
                ]
                if regions is not None
                else [],
                "dishes": [
                    {
                        "dishId": dish_ids[key],
                        "name": foods[key]["name_vi"],
                        **(
                            {"referencePortion": True}
                            if food_attributes(key).get("entity_type") == "RECIPE"
                            else {}
                        ),
                    }
                    for key in food_ids
                ],
            }
        )
    return suggestions


def http_suggestions(db, detections):
    """Resolve model class IDs against our own KB, never remote dish/DB IDs."""
    prediction = {
        "schema_version": "1.0.0",
        "warnings": [],
        "detections": [
            {
                "detection_id": str(i),
                "dataset_class_id": d["vietfoodClassId"],
                "label": d["name"],
                "confidence": d["confidence"],
                "portion": {"estimated_mass_g": d.get("grams")},
            }
            for i, d in enumerate(detections)
        ],
    }
    try:
        tools, kb, foods, sources = _catalog()
        candidates = tools.adapter_candidates(kb, prediction)
        labels = {
            entry["model_label"]: entry["name_vi"] for entry in kb["mapping"]["entries"]
        }
        scores = {
            row["detection_id"]: row["confidence"] for row in prediction["detections"]
        }
        dish_ids = {
            key: _import_food(db, foods[key], sources)
            for key in sorted(
                {key for row in candidates for key in row["candidate_food_ids"]}
            )
        }
        regions = {
            str(i): {
                "imageIndex": detection.get("imageIndex", 0),
                "bbox": detection["bbox"],
            }
            for i, detection in enumerate(detections)
            if detection.get("bbox") is not None
        }
        return group_suggestions(candidates, scores, labels, foods, dish_ids, regions)
    except (ValueError, KeyError) as exc:
        raise AppException(
            "VISION_UNAVAILABLE", "Invalid VietFood mapping", 502
        ) from exc

import json
import logging
import os
from collections import defaultdict
from functools import lru_cache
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
logger = logging.getLogger(__name__)
_ready = False


def _load_module(name, path):
    spec = spec_from_file_location(name, path)
    module = module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


@lru_cache(maxsize=1)
def _catalog():
    tools = _load_module("vietfood_kb", AI / "src/rag/vietfood_kb.py")
    kb = tools.load_kb(KB_DIR)
    tools.validate(kb)
    foods = {food["food_id"]: food for food in kb["food"]["foods"]}
    sources = {source["source_id"]: source for source in kb["sources"]["sources"]}
    return tools, kb, foods, sources


def _import_food(db, food, sources):
    source = sources[food["nutrition"]["source_id"]]
    return dish_repository.import_vietfood(db, food, source)


@lru_cache(maxsize=1)
def reference_recipes():
    return json.loads(
        (KB_DIR / "data/reference_recipes.json").read_text(encoding="utf-8")
    )


def import_catalog(db):
    _, _, foods, sources = _catalog()
    for food in foods.values():
        _import_food(db, food, sources)
    for food_id, recipe in reference_recipes().items():
        dish_repository.import_reference_recipe(db, food_id, recipe)
    return len(foods) + len(reference_recipes())


def _assets_present():
    return all(
        find_spec(name) is not None
        for name in (
            "torch",
            "torchvision",
            "ultralytics",
            "PIL",
            "jsonschema",
        )
    ) and all(
        path.is_file()
        for path in (
            MODEL_DIR / "models/food_detector.pt",
            MODEL_DIR / "models/portion_foodcnn_v2.pt",
            KB_DIR / "data/food_kb.json",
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
    adapter = _load_module("vietfood_adapter", AI / "src/vision/vietfood_adapter.py")
    return adapter.FoodAdapter(MODEL_DIR, device="cpu")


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
                    {"dishId": dish_ids[key], "name": foods[key]["name_vi"]}
                    for key in food_ids
                ],
            }
        )
    return suggestions


def recognize(db, images):
    if not available() and not initialize():
        raise AppException(
            "VISION_UNAVAILABLE", "VietFood assets or libraries missing", 503
        )

    from PIL import Image, UnidentifiedImageError

    with LOCK:
        try:
            model = _model()
            tools, kb, foods, sources = _catalog()
        except Exception as exc:
            logger.exception("Could not initialize VietFood")
            raise AppException(
                "VISION_UNAVAILABLE", "Could not initialize VietFood", 503
            ) from exc
        try:
            predictions = [model.predict(content) for _, content in images]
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

    return suggestions_from_prediction(db, predictions)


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
        return suggestions_from_prediction(db, prediction)[0]
    except (ValueError, KeyError) as exc:
        raise AppException(
            "VISION_UNAVAILABLE", "Invalid VietFood mapping", 502
        ) from exc


def suggestions_from_prediction(db, prediction):
    predictions = prediction if isinstance(prediction, list) else [prediction]
    tools, kb, foods, sources = _catalog()
    labels = {
        entry["model_label"]: entry["name_vi"] for entry in kb["mapping"]["entries"]
    }
    candidates, scores, regions = [], {}, {}
    warnings = set()
    seen_images = set()
    for index, prediction in enumerate(predictions):
        image = prediction.get("image", {})
        width, height = image.get("width"), image.get("height")
        image_hash = image.get("sha256_rgb")
        if image_hash is not None and image_hash in seen_images:
            raise AppException(
                "DUPLICATE_IMAGE", "Do not upload the same image twice", 422
            )
        seen_images.add(image_hash)
        warnings.update(prediction["warnings"])
        for detection in prediction["detections"]:
            key = (index, detection["detection_id"])
            scores[key] = detection["confidence"]
            if width and height and detection.get("bbox_xyxy"):
                x1, y1, x2, y2 = detection["bbox_xyxy"]
                regions[key] = {
                    "imageIndex": index,
                    "bbox": (x1 / width, y1 / height, x2 / width, y2 / height),
                }
        for row in tools.adapter_candidates(kb, prediction):
            candidates.append(row | {"detection_id": (index, row["detection_id"])})
    food_ids = {food_id for row in candidates for food_id in row["candidate_food_ids"]}
    dish_ids = {
        food_id: _import_food(db, foods[food_id], sources)
        for food_id in sorted(food_ids)
    }
    suggestions = group_suggestions(
        candidates, scores, labels, foods, dish_ids, regions
    )
    for suggestion in suggestions:
        if suggestion["name"] == "Canh" and not suggestion["dishes"]:
            suggestion["dishes"] = [
                {
                    "dishId": dish_repository.import_reference_recipe(db, key, recipe),
                    "name": recipe["name"],
                    "referencePortion": True,
                }
                for key, recipe in reference_recipes().items()
            ]
    return suggestions, sorted(warnings)

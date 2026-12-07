"""Train and evaluate an expanded VietFood checkpoint with a precision floor."""

import argparse
import hashlib
import json
import shutil
from collections import Counter
from io import BytesIO
from pathlib import Path
from zipfile import ZipFile

import numpy as np
import torch
import yaml
from PIL import Image, ImageOps
from ultralytics import YOLO
from ultralytics.models.yolo.detect import DetectionTrainer


STREET_NAMES = [
    "Steamed Rice Rolls", "Vietnamese pyramid rice dumpling", "Grilled Pork Banh Mi",
    "Hue-style Spicy Beef Noodle Soup", "Grilled Pork with Vermicelli", "Vermicelli with Tofu",
    "Grilled Pork Vermicelli", "Pork Offal Porridge", "Flattened green rice", "Broken Rice",
    "Fried Rice", "Beef Pho", "Spring Rolls", "Sticky Rice",
]
STREET_TO_VIETFOOD = {0: 2, 1: 68, 2: 4, 3: 12, 4: 13, 5: 14, 6: 69,
                      7: 64, 8: 70, 9: 26, 11: 46, 12: 33, 13: 57}
NEW_NAMES = {68: "Banh gio", 69: "Bun thit nuong", 70: "Com (flattened green rice)"}
APP_IDS = set(range(68)) - {20, 27, 29, 30, 32, 42, 49, 50, 52, 55, 56}
FOOD_IDS = set(range(68)) - {27}
BASE_THRESHOLD = 0.6494140625
THRESHOLDS = sorted({round(i / 100, 2) for i in range(15, 100, 2)} | {BASE_THRESHOLD})
SPLITS = ("test", "valid", "train")


class ExpandedTrainer(DetectionTrainer):
    def get_model(self, cfg=None, weights=None, verbose=True):
        model = super().get_model(cfg, weights, verbose)
        if weights is not None:
            # Preserve the original classification rows when Ultralytics builds a wider head.
            old_head, new_head = weights.model[-1], model.model[-1]
            with torch.no_grad():
                for old, new in zip(old_head.cv3, new_head.cv3, strict=True):
                    new[-1].weight[:old_head.nc].copy_(old[-1].weight)
                    new[-1].bias[:old_head.nc].copy_(old[-1].bias)
                    # Random rows can produce large logits on pretrained features.
                    # Start new classes at the low prior supplied by Detect.bias_init().
                    new[-1].weight[old_head.nc:].zero_()
        return model


def read_boxes(text, class_count):
    result = []
    for line in text.splitlines():
        if line.strip():
            cls, *coords = map(float, line.split())
            if cls != int(cls) or not 0 <= cls < class_count or not np.isfinite(coords).all():
                raise ValueError(f"Invalid YOLO annotation: {line}")
            if len(coords) == 4:
                x, y, w, h = coords
            elif len(coords) >= 6 and len(coords) % 2 == 0 and all(0 <= v <= 1 for v in coords):
                xs, ys = coords[::2], coords[1::2]
                w, h = max(xs)-min(xs), max(ys)-min(ys)
                x, y = min(xs)+w/2, min(ys)+h/2
            else:
                raise ValueError(f"Invalid YOLO box or polygon: {line}")
            if not (0 <= x <= 1 and 0 <= y <= 1 and 0 < w <= 1 and 0 < h <= 1):
                raise ValueError(f"Invalid normalized box: {line}")
            result.append((int(cls), x, y, w, h))
    return result


def prepare(reference, street_zip, destination, reference_limit, seed, street_class_cap=120):
    reviews = {}
    output = {}
    seen = set()
    signatures = {split: [] for split in SPLITS}
    rng = np.random.default_rng(seed)
    with ZipFile(street_zip) as street:
        spec = yaml.safe_load(street.read("data.yaml"))
        if spec["names"] != STREET_NAMES:
            raise ValueError("StreetFood class order changed. Review the mapping before training.")
        entries = set(street.namelist())
        street_ids = set()
        for split in SPLITS:
            output[split] = {"reference": [], "street": []}
            for source in ("reference", "street"):
                matrix = output[split][source]
                directory = destination / "images" / split
                label_dir = destination / "labels" / split
                directory.mkdir(parents=True, exist_ok=True)
                label_dir.mkdir(parents=True, exist_ok=True)
                if source == "reference":
                    paths = sorted(p for p in (reference / "images" / split).iterdir() if p.is_file())
                    reference_labels = {
                        path: read_boxes((reference / "labels" / split / f"{path.stem}.txt").read_text(), 68)
                        for path in paths
                    }
                    if split == "train":
                        multiple = [p for p in paths if len({c for c, *_ in reference_labels[p]} & FOOD_IDS) >= 2]
                        single = sorted(set(paths) - set(multiple))
                        # The upstream training sample contains pre-generated mosaics and is skewed
                        # toward multi-label images. Keep all available single-food examples first.
                        rng.shuffle(single)
                        rng.shuffle(multiple)
                        single = single[:reference_limit]
                        multi_limit = reference_limit - len(single)
                        if single:
                            multi_limit = min(multi_limit, len(single) * 2)
                        paths = sorted(single + multiple[:multi_limit])
                else:
                    paths = sorted(p for p in entries if p.startswith(f"{split}/images/") and p.lower().endswith((".jpg", ".jpeg", ".png")))
                    if split == "train":
                        rng.shuffle(paths)
                counts = Counter()
                train_class_images = Counter()
                for entry in paths:
                    if source == "reference":
                        image = entry.read_bytes()
                        boxes = reference_labels[entry]
                    else:
                        filename = Path(entry)
                        label = f"{split}/labels/{filename.stem}.txt"
                        if label not in entries:
                            counts["unlabeled_skipped"] += 1
                            continue
                        boxes = read_boxes(street.read(label).decode(), 14)
                        if not boxes or any(row[0] not in STREET_TO_VIETFOOD for row in boxes):
                            counts["ambiguous_or_empty_skipped"] += 1
                            continue
                        boxes = [(STREET_TO_VIETFOOD[c], *xywh) for c, *xywh in boxes]
                        image_classes = {c for c, *_ in boxes}
                        original = (filename.stem.split(".rf.")[0], tuple(sorted(image_classes)))
                        if original in street_ids:
                            counts["repeated_source_id_skipped"] += 1
                            continue
                        if split == "train" and all(train_class_images[c] >= street_class_cap for c in image_classes):
                            counts["dominant_class_skipped"] += 1
                            continue
                        image = street.read(entry)
                    digest = hashlib.sha256(image).hexdigest()
                    if digest in seen:
                        counts["identical_skipped"] += 1
                        continue
                    with Image.open(BytesIO(image)) as photo:
                        thumbnail = np.asarray(ImageOps.exif_transpose(photo).convert("L").resize((9, 8)))
                    signature = int.from_bytes(np.packbits(thumbnail[:, 1:] > thumbnail[:, :-1]).tobytes(), "big")
                    if any((signature ^ other).bit_count() <= 4 for held_out in SPLITS if held_out != split
                           for other in signatures[held_out]):
                        counts["similar_cross_split_skipped"] += 1
                        continue
                    seen.add(digest)
                    signatures[split].append(signature)
                    if source == "street":
                        street_ids.add(original)
                    if source == "street" and split == "train":
                        train_class_images.update(image_classes)
                    name = f"{source}_{len(matrix):06d}"
                    path = directory / (name + Path(entry).suffix.lower())
                    path.write_bytes(image)
                    (label_dir / f"{name}.txt").write_text(
                        "".join(" ".join(map(str, row)) + "\n" for row in boxes), encoding="utf-8"
                    )
                    matrix.append((path, boxes))
                reviews[f"{source}/{split}"] = dict(counts, images=len(matrix),
                    class_boxes=dict(Counter(c for _, boxes in matrix for c, *_ in boxes)),
                    multi_dish=sum(len({c for c, *_ in boxes if c != 27}) > 1 for _, boxes in matrix))
                if not matrix:
                    raise ValueError(f"No usable images for {source}/{split}.")
    return output, reviews


def evaluate(model, examples, scopes, device):
    # Accumulate predictions in confidence bins, then sum bins above each threshold.
    hist = np.zeros((len(scopes), len(THRESHOLDS), 2), dtype=int)
    truth = np.zeros(len(scopes), dtype=int)
    for offset in range(0, len(examples), 8):
        batch = examples[offset:offset + 8]
        images = []
        for path, _ in batch:
            with Image.open(path) as raw:
                images.append(ImageOps.exif_transpose(raw).convert("RGB"))
        predictions = model.predict(images, imgsz=640, rect=False, conf=0.01, iou=0.7,
                                    max_det=300, device=device, half=device != "cpu", verbose=False)
        for (_, labels), pred in zip(batch, predictions, strict=True):
            boxes = pred.boxes.cpu().numpy()
            ground = {}
            for cls, x, y, w, h in labels:
                ground.setdefault(cls, []).append((x-w/2, y-h/2, x+w/2, y+h/2))
            by_class = {c: np.asarray(rows) for c, rows in ground.items()}
            matched = {c: set() for c in ground}
            active = [i for i, (ids, multi) in enumerate(scopes)
                      if not multi or len(ground.keys() & ids) >= 2]
            for i in active:
                truth[i] += sum(len(ground[c]) for c in ground.keys() & scopes[i][0])
            for j in np.argsort(-boxes.conf):
                c, box = int(boxes.cls[j]), boxes.xyxyn[j]
                index = np.searchsorted(THRESHOLDS, boxes.conf[j], side="right") - 1
                if index < 0 or c == 27:
                    continue
                candidates = by_class.get(c)
                tp = False
                if candidates is not None:
                    common = np.maximum(0, np.minimum(candidates[:, 2:], box[2:]) -
                                        np.maximum(candidates[:, :2], box[:2])).prod(axis=1)
                    area = (candidates[:, 2:] - candidates[:, :2]).prod(axis=1)
                    union = area + np.prod(np.maximum(0, box[2:]-box[:2])) - common
                    iou = np.divide(common, union, out=np.zeros_like(common), where=union > 0)
                    iou[list(matched[c])] = -1
                    best = int(iou.argmax())
                    tp = iou[best] >= .5
                    if tp:
                        matched[c].add(best)
                for i in active:
                    if c in scopes[i][0]:
                        hist[i, index, 0 if tp else 1] += 1
    return hist[:, ::-1, :].cumsum(axis=1)[:, ::-1, :], truth


def metrics(result, scope, threshold):
    hist, truth = result
    tp, fp = map(int, hist[scope, threshold])
    total = int(truth[scope])
    return {"tp": tp, "fp": fp, "fn": total-tp,
            "precision": tp/(tp+fp) if tp+fp else 0,
            "recall": tp/total if total else None}


def calibrate(validation, focus):
    base_index = THRESHOLDS.index(BASE_THRESHOLD)
    guards = [
        (validation[source][1], group, metrics(validation[source][0], group, base_index))
        for source, groups in (("reference", (0, 1, 2, 3, 4)), ("street", (0, 2, 4)))
        for group in groups
    ]
    if any(anchor["recall"] is None for _, _, anchor in guards):
        return None
    safe = []
    for i in range(len(THRESHOLDS)):
        if all((row := metrics(candidate, group, i))["tp"] and row["precision"] >= anchor["precision"]
               for candidate, group, anchor in guards):
            safe.append(i)
    candidate = validation["reference"][1]
    return max(safe, key=lambda i: (metrics(candidate, focus, i)["recall"], THRESHOLDS[i])) if safe else None


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--reference", type=Path, required=True, help="VietFood root with images/ and labels/")
    parser.add_argument("--street-zip", type=Path, required=True)
    parser.add_argument("--checkpoint", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--reference-train", type=int, default=1800)
    parser.add_argument("--epochs", type=int, default=3)
    parser.add_argument("--batch", type=int, default=4)
    parser.add_argument("--imgsz", type=int, default=512)
    parser.add_argument("--street-class-cap", type=int, default=120)
    parser.add_argument("--eval-limit", type=int, help="Optional maximum evaluation images per split and source.")
    parser.add_argument("--device", default="0")
    args = parser.parse_args()
    args.out = args.out.resolve()
    args.out.mkdir(parents=True, exist_ok=False)
    data = args.out / "dataset"
    base = YOLO(str(args.checkpoint.resolve()))
    if base.task != "detect" or base.names[27] != "Con nguoi" or set(base.names) != set(range(68)):
        raise ValueError("Expected the 68-class VietFood detector.")
    names = base.names | NEW_NAMES
    examples, review = prepare(args.reference, args.street_zip, data, args.reference_train, 42, args.street_class_cap)
    (args.out / "dataset_audit.json").write_text(json.dumps(review, indent=2))
    data_yaml = data / "data.yaml"
    rng = np.random.default_rng(43)
    if args.eval_limit is not None:
        for split in ("valid", "test"):
            for source, images in examples[split].items():
                if len(images) > args.eval_limit:
                    examples[split][source] = [images[i] for i in sorted(
                        rng.choice(len(images), args.eval_limit, replace=False))]
    validation_list = data / "validation.txt"
    validation_list.write_text("\n".join(str(path) for images in examples["valid"].values()
                                         for path, _ in images) + "\n", encoding="utf-8")
    data_yaml.write_text(yaml.safe_dump({"path": str(data), "train": "images/train",
        "val": str(validation_list), "names": names}))
    print("Images:", {k: v["images"] for k, v in review.items()}, flush=True)
    train = YOLO(str(args.checkpoint.resolve()))
    train.train(trainer=ExpandedTrainer, data=str(data_yaml), project=str(args.out), name="train",
                device=args.device, epochs=args.epochs, imgsz=args.imgsz, batch=args.batch, workers=2,
                freeze=10, optimizer="AdamW", lr0=0.00012, warmup_bias_lr=0, warmup_epochs=.25,
                mosaic=0, close_mosaic=0, mixup=0, hsv_v=.25, scale=.20, degrees=5,
                plots=False, seed=42, amp=args.device != "cpu")
    # Scope 4 includes new predictions on reference to count unmatched proposals conservatively.
    scope = [(APP_IDS, False), (APP_IDS, True), (FOOD_IDS, False), (FOOD_IDS, True),
             (FOOD_IDS | NEW_NAMES.keys(), False), *[({c}, False) for c in NEW_NAMES]]
    labels = ["app", "app_multi", "food", "food_multi", "expanded", *NEW_NAMES.values()]
    old_index = THRESHOLDS.index(BASE_THRESHOLD)
    baseline = {source: evaluate(base, batch, scope, args.device)
                for source, batch in examples["valid"].items()}
    trials = []
    seen_weights = set()
    for filename in ("best.pt", "last.pt"):
        path = args.out / "train" / "weights" / filename
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        if digest in seen_weights:
            continue
        seen_weights.add(digest)
        predictor = YOLO(str(path))
        if predictor.names != names:
            raise RuntimeError("Candidate class IDs changed.")
        print("Evaluating on validation:", filename, flush=True)
        validation = {source: (baseline[source], evaluate(predictor, batch, scope, args.device))
                      for source, batch in examples["valid"].items()}
        trials.append((path, validation, calibrate(validation, focus=1)))
        del predictor
    eligible = [(path, val, i) for path, val, i in trials if i is not None]
    candidate_path, validation, index = max(
        eligible, key=lambda trial: metrics(trial[1]["reference"][1], 1, trial[2])["recall"]
    ) if eligible else trials[0]
    candidate = YOLO(str(candidate_path))
    shutil.copyfile(candidate_path, args.out / "candidate.pt")
    baseline_calibration = {source: (old, old) for source, old in baseline.items()}
    baseline_index = calibrate(baseline_calibration, focus=1)
    chosen = old_index if index is None else index
    report = {"validation_precision_floor_met": index is not None,
              "checkpoint_selected": candidate_path.name,
              "candidate_threshold": THRESHOLDS[chosen],
              "baseline_recalibrated_threshold": THRESHOLDS[baseline_index if baseline_index is not None else old_index],
              "evaluation_images": {split: {source: len(images) for source, images in groups.items()}
                                    for split, groups in examples.items() if split != "train"},
              "tests": {}}
    for source in ("reference", "street"):
        print("Evaluating on test:", source, flush=True)
        batch = examples["test"][source]
        before = evaluate(base, batch, scope, args.device)
        after = evaluate(candidate, batch, scope, args.device)
        report["tests"][source] = {name: {"baseline": metrics(before, i, old_index),
                                         "baseline_recalibrated": metrics(before, i, baseline_index if baseline_index is not None else old_index),
                                         "candidate_same_threshold": metrics(after, i, old_index),
                                         "candidate": metrics(after, i, chosen)}
                                   for i, name in enumerate(labels)}
    reference = report["tests"]["reference"]
    street = report["tests"]["street"]
    precision_ok = all(report["tests"][s][k]["candidate"]["tp"] and
                       report["tests"][s][k]["candidate"]["precision"] >= report["tests"][s][k]["baseline"]["precision"]
                       for s, groups in (("reference", labels[:5]), ("street", ("app", "food", "expanded")))
                       for k in groups)
    recall_up = all(reference[name]["candidate"]["recall"] > reference[name]["baseline"]["recall"]
                    for name in ("app_multi", "food_multi"))
    report["benchmark_pass"] = index is not None and precision_ok and recall_up
    new_street = validation["street"][1]
    report["new_classes"] = {
        name: {
            "validated": all(row["tp"] >= 15 and row["precision"] >= .90 for row in (val, test)),
            "validation_labeled_boxes": val["tp"] + val["fn"],
            "test_labeled_boxes": test["tp"] + test["fn"],
        }
        for i, name in enumerate(NEW_NAMES.values())
        for val, test in [(metrics(new_street, 5+i, chosen), street[name]["candidate"])]
    }
    report["expanded_benchmark_pass"] = report["benchmark_pass"] and all(
        row["validated"] for row in report["new_classes"].values()
    )
    (args.out / "comparison.json").write_text(json.dumps(report, indent=2))
    print(json.dumps(report, indent=2))


if __name__ == "__main__":
    main()

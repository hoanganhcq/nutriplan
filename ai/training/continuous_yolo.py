"""Internal NutriPlan worker for visual review and incremental YOLO training."""

import argparse
import json
import math
import os
import time
from contextlib import contextmanager
from datetime import datetime, timedelta, timezone
from hashlib import file_digest, sha256
from http.client import HTTPException
from pathlib import Path
from shutil import copyfile
from tempfile import TemporaryDirectory

from ai.src.vision import model_registry as models
from ai.training.learning_dataset import (
    IMAGE_EXTENSIONS,
    MODEL_PACKAGE,
    database,
    image_hash,
    normalized_image,
    parse_labels,
    review_next,
    submit,
    taxonomy,
)
from ai.training.release_yolo import publish_latest
from ai.training.reviewer_evaluation import evaluate

DEFAULT_ROOT = Path(os.environ.get("LOCALAPPDATA", Path.home() / ".local/share"))
DEFAULT_ROOT = DEFAULT_ROOT / "NutriPlan/yolo-learning"
TEAM_DATA = models.ROOT / "data/continuous_learning"
MIN_NEW_IMAGES = 100
SPLITS = ("train", "val", "test")
VIETNAM_TIME = timezone(timedelta(hours=7))


def file_hash(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


@contextmanager
def worker_lock(root):
    root.mkdir(parents=True, exist_ok=True)
    with (root / ".worker.lock").open("a+b") as lock:
        # Advisory lock released by the OS on process exit.
        if os.name == "nt":
            import msvcrt

            lock.seek(0)
            msvcrt.locking(lock.fileno(), msvcrt.LK_NBLCK, 1)
        else:
            import fcntl

            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        yield


def reference_dataset(root, names):
    """Validate the fixed local replay, validation and holdout splits."""
    split_by_hash = {}
    digest = sha256()
    for split in SPLITS:
        source = root / "images" / split
        paths = sorted(
            path
            for path in source.rglob("*")
            if path.is_file() and path.suffix.lower() in IMAGE_EXTENSIONS
        )
        if not paths:
            raise ValueError(f"Missing labeled reference images in images/{split}")
        annotated = False
        for photo in paths:
            label = (
                root / "labels" / split / photo.relative_to(source).with_suffix(".txt")
            )
            for path in (photo, label):
                if (
                    not path.resolve().is_relative_to(root.resolve())
                    or not path.is_file()
                ):
                    raise ValueError(
                        f"Reference file missing or outside dataset: {path.name}"
                    )
            annotation = label.read_text(encoding="utf-8-sig")
            if parse_labels(annotation, names, allow_empty=True):
                annotated = True
            fingerprint = image_hash(normalized_image(photo))
            if split_by_hash.setdefault(fingerprint, split) != split:
                raise ValueError("A reference image appears in more than one split")
            digest.update(f"{split}:{fingerprint}:{file_hash(label)}\n".encode())
        if not annotated:
            raise ValueError(f"Reference split {split} contains no annotated food")
    return digest.hexdigest(), set(split_by_hash)


def approved_ids(db, excluded, gold_hash=None):
    rows = db.execute(
        "SELECT id, image_hash, processed_round FROM samples "
        "WHERE state = 'approved' AND (? IS NULL OR review_gold_sha256 = ?)",
        (gold_hash, gold_hash),
    )
    return [
        (row["id"], row["processed_round"] is None)
        for row in rows
        if row["image_hash"] not in excluded
    ]


def write_dataset(root, staging, reference, names, sample_ids):
    images = staging / "images/train"
    labels = staging / "labels/train"
    images.mkdir(parents=True)
    labels.mkdir(parents=True)
    manifest = []
    with database(root) as db:
        for sample_id in sample_ids:
            row = db.execute(
                "SELECT image_hash, image, labels FROM samples "
                "WHERE id = ? AND state = 'approved'",
                (sample_id,),
            ).fetchone()
            if row is None:
                raise RuntimeError("Approved training sample changed during export")
            name = row["image_hash"]
            (images / f"{name}.jpg").write_bytes(row["image"])
            (labels / f"{name}.txt").write_text(row["labels"], encoding="utf-8")
            manifest.append(name)
    config = staging / "data.yaml"
    config.write_text(
        json.dumps(
            {
                "train": [str(reference / "images/train"), str(images)],
                "val": str(reference / "images/val"),
                "test": str(reference / "images/test"),
                "names": names,
            },
            ensure_ascii=False,
        ),
        encoding="utf-8",
    )
    return config, manifest


def baseline_weights(root, row):
    if row:
        path = (root / row["weights_path"]).resolve()
        if not path.is_relative_to(root):
            raise ValueError("Previous checkpoint is outside the learning workspace")
        expected = row["weights_hash"]
    else:
        path = MODEL_PACKAGE / "models/food_detector.pt"
        manifest = json.loads(
            (MODEL_PACKAGE / "manifest.json").read_text(encoding="utf-8")
        )
        expected = next(
            entry["sha256"]
            for entry in manifest["files"]
            if entry["path"] == "models/food_detector.pt"
        )
    if file_hash(path) != expected:
        raise ValueError("Baseline checkpoint checksum does not match")
    return path


def train_and_compare(base, dataset, run, names, device, epochs):
    os.environ["YOLO_OFFLINE"] = "true"
    os.environ["YOLO_AUTOINSTALL"] = "false"
    config_dir = run / "ultralytics"
    assets = config_dir / "Ultralytics"
    assets.mkdir(parents=True)
    os.environ["YOLO_CONFIG_DIR"] = str(config_dir)
    from matplotlib import get_data_path

    from ultralytics import YOLO, settings

    font = Path(get_data_path()) / "fonts/ttf/DejaVuSans.ttf"
    copyfile(font, assets / "Arial.ttf")
    copyfile(font, assets / "Arial.Unicode.ttf")
    settings.update({"sync": False})
    model = YOLO(str(base))
    if model.names != names:
        raise ValueError("Baseline class IDs do not match the VietFood taxonomy")
    options = {
        "data": str(dataset),
        "device": device,
        "imgsz": 640,
        "workers": 0,
        "batch": 2,
        "plots": False,
    }
    baseline = model.val(
        **options, split="test", project=str(run), name="baseline-test", verbose=False
    ).box
    # Validation may fuse layers in place. Fine-tune from the original weights.
    del model
    model = YOLO(str(base))
    model.train(
        **options,
        epochs=epochs,
        optimizer="AdamW",
        lr0=0.0001,
        amp=False,
        project=str(run),
        name="fine-tune",
        exist_ok=False,
    )
    candidate = Path(model.trainer.best)
    trained = YOLO(str(candidate))
    if trained.names != names:
        raise ValueError("Candidate class IDs do not match the VietFood taxonomy")
    scored = trained.val(
        **options, split="test", project=str(run), name="candidate-test", verbose=False
    ).box
    return candidate, tuple(
        float(value) for value in (baseline.map, scored.map, baseline.mr, scored.mr)
    )


def train_if_ready(
    root, reference, min_new, device, epochs, gold_hash=None, gold_images=()
):
    day = datetime.now(VIETNAM_TIME).date().isoformat()
    with database(root) as db:
        if db.execute("SELECT 1 FROM rounds WHERE day = ?", (day,)).fetchone():
            return "daily_round_already_started"
        if (
            sum(is_new for _, is_new in approved_ids(db, gold_images, gold_hash))
            < min_new
        ):
            return "collecting"
    names = taxonomy()
    signature, excluded = reference_dataset(reference, names)
    if excluded.intersection(gold_images):
        raise ValueError(
            "Reviewer cases must be independent of the YOLO reference dataset"
        )
    excluded.update(gold_images)
    with database(root) as db:
        old = db.execute(
            "SELECT reference_hash FROM rounds ORDER BY id LIMIT 1"
        ).fetchone()
        if old and old["reference_hash"] != signature:
            raise ValueError(
                "Use the same reference dataset for all rounds in this workspace"
            )
        ids = approved_ids(db, excluded, gold_hash)
        new_count = sum(is_new for _, is_new in ids)
        if new_count < min_new:
            return "collecting_unique_images"
        latest = db.execute(
            "SELECT weights_path, weights_hash FROM rounds "
            "WHERE state = 'validated' "
            "AND (? IS NULL OR review_gold_sha256 IS NOT NULL) "
            "ORDER BY id DESC LIMIT 1",
            (gold_hash,),
        ).fetchone()
        baseline = baseline_weights(root, latest)
        round_id = db.execute(
            "INSERT INTO rounds (day, state, reference_hash, new_samples, "
            "review_gold_sha256) "
            "VALUES (?, ?, ?, ?, ?)",
            (day, "training", signature, new_count, gold_hash),
        ).lastrowid
    run = root / "runs" / f"round-{round_id}"
    try:
        run.mkdir(parents=True)
        with TemporaryDirectory(dir=root, prefix="training-data-") as staging:
            config, manifest = write_dataset(
                root,
                Path(staging),
                reference,
                names,
                [sample_id for sample_id, _ in ids],
            )
            (run / "approved-images.json").write_text(
                json.dumps(manifest), encoding="utf-8"
            )
            candidate, metrics = train_and_compare(
                baseline, config, run, names, device, epochs
            )
        candidate = candidate.resolve()
        if not candidate.is_relative_to(run.resolve()):
            raise ValueError("Candidate checkpoint is outside the current run")
        if not all(math.isfinite(metric) for metric in metrics):
            raise RuntimeError("Holdout evaluation returned invalid metrics")
        state = "validated" if models.improves(metrics) else "no_improvement"
        with database(root) as db:
            db.execute(
                """UPDATE rounds SET state = ?, baseline_map = ?, candidate_map = ?,
                   baseline_recall = ?, candidate_recall = ?, weights_path = ?,
                   weights_hash = ? WHERE id = ?""",
                (
                    state,
                    *metrics,
                    str(candidate.relative_to(root)),
                    file_hash(candidate),
                    round_id,
                ),
            )
            db.executemany(
                "UPDATE samples SET processed_round = ? WHERE id = ?",
                ((round_id, sample_id) for sample_id, is_new in ids if is_new),
            )
        return state
    except BaseException:
        with database(root) as db:
            db.execute("UPDATE rounds SET state = 'failed' WHERE id = ?", (round_id,))
        raise


def status(root):
    with database(root) as db:
        statuses = dict(
            db.execute("SELECT state, COUNT(*) FROM samples GROUP BY state")
        )
        unprocessed = db.execute(
            "SELECT COUNT(*) FROM samples "
            "WHERE state = 'approved' AND processed_round IS NULL"
        ).fetchone()[0]
        last = db.execute("SELECT * FROM rounds ORDER BY id DESC LIMIT 1").fetchone()
    return {
        "samples": statuses,
        "new_approved": unprocessed,
        "last_round": dict(last) if last else None,
    }


def submit_directory(root, incoming, seen=None):
    images = incoming / "images"
    counts = {"submitted": 0, "duplicates": 0, "invalid": 0}
    for image in sorted(images.rglob("*")):
        if not image.is_file() or image.suffix.lower() not in IMAGE_EXTENSIONS:
            continue
        labels = incoming / "labels" / image.relative_to(images).with_suffix(".txt")
        if not all(path.resolve().is_relative_to(incoming) for path in (image, labels)):
            counts["invalid"] += 1
            continue
        try:
            signature = tuple(
                (p.stat().st_mtime_ns, p.stat().st_size) for p in (image, labels)
            )
            if seen is not None and seen.get(image) == signature:
                continue
            outcome = submit(root, image, labels)
        except (ValueError, OSError):
            counts["invalid"] += 1
            continue
        counts["duplicates" if outcome["duplicate"] else "submitted"] += 1
        if seen is not None:
            seen[image] = signature
    return counts


def run(root, args):
    registry = (
        models.Registry.from_environment() if getattr(args, "publish", False) else None
    )
    contract = models.serving_contract() if registry else None
    gold_dir = getattr(args, "review_gold", None)
    seen = {}
    summary, gold_images = None, set()
    checked_manifest = None
    with worker_lock(root):
        with database(root) as db:
            db.execute(
                "UPDATE rounds SET state = 'interrupted' WHERE state = 'training'"
            )
        while True:
            if args.command == "watch" and args.incoming:
                incoming = submit_directory(root, args.incoming.resolve(), seen)
                if any(incoming.values()):
                    print(json.dumps({"incoming": incoming}), flush=True)
            if gold_dir:
                try:
                    manifest = (gold_dir / "cases.json").read_bytes()
                    if manifest != checked_manifest:
                        evidence, evaluated_images = evaluate(gold_dir.resolve())
                        print(json.dumps({"review_evaluation": evidence}), flush=True)
                        if not evidence["passed"]:
                            raise ValueError(
                                "The reviewer missed its quality thresholds"
                            )
                        with database(root) as db:
                            db.execute(
                                "UPDATE samples SET state = 'pending', "
                                "processed_round = NULL, review_after = 0 "
                                "WHERE state = 'approved' "
                                "AND review_gold_sha256 IS NOT ?",
                                (evidence["gold_sha256"],),
                            )
                        summary = evidence
                        gold_images = evaluated_images
                        checked_manifest = manifest
                except (
                    OSError,
                    HTTPException,
                    ValueError,
                    KeyError,
                    TypeError,
                    IndexError,
                ) as exc:
                    if args.command != "watch":
                        raise
                    print(
                        f"Reviewer evaluation deferred ({type(exc).__name__})",
                        flush=True,
                    )
                    time.sleep(60)
                    continue
            gold_hash = summary["gold_sha256"] if summary else None
            for _ in range(20):
                outcome = review_next(root, gold_hash)
                if outcome is None:
                    break
                print(json.dumps(outcome), flush=True)
                if outcome["reason"] == "review_retry":
                    break
            if args.command != "review":
                try:
                    result = train_if_ready(
                        root,
                        args.reference.resolve(),
                        args.min_new,
                        args.device,
                        args.epochs,
                        gold_hash,
                        gold_images,
                    )
                    print(json.dumps({"training": result}), flush=True)
                except (ValueError, RuntimeError, OSError) as exc:
                    print(f"Training deferred: {exc}", flush=True)
                    if args.command == "once":
                        raise
            if registry:
                try:
                    print(
                        json.dumps(
                            {
                                "release": publish_latest(
                                    root, registry, contract, summary
                                )
                            }
                        ),
                        flush=True,
                    )
                except Exception as exc:
                    print(f"Release deferred ({type(exc).__name__})", flush=True)
                    if args.command == "once":
                        raise
            if args.command != "watch":
                return
            time.sleep(60)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--root", type=Path, default=DEFAULT_ROOT)
    commands = parser.add_subparsers(dest="command", required=True)
    submission = commands.add_parser("submit")
    submission.add_argument("image", type=Path)
    submission.add_argument("labels", type=Path)
    commands.add_parser("submit-dir").add_argument("incoming", type=Path)
    commands.add_parser("status")
    commands.add_parser("review")
    commands.add_parser("review-eval").add_argument("gold", type=Path)
    for name in ("once", "watch"):
        worker = commands.add_parser(name)
        worker.add_argument("--reference", type=Path, default=TEAM_DATA / "reference")
        worker.add_argument("--min-new", type=int, default=MIN_NEW_IMAGES)
        worker.add_argument("--epochs", type=int, default=5)
        worker.add_argument("--device", default="cpu")
        worker.add_argument("--review-gold", type=Path)
        worker.add_argument("--publish", action="store_true")
        if name == "watch":
            worker.add_argument("--incoming", type=Path, default=TEAM_DATA / "incoming")
    args = parser.parse_args()
    root = args.root.resolve()
    if args.command == "submit":
        print(json.dumps(submit(root, args.image, args.labels)))
    elif args.command == "submit-dir":
        print(json.dumps(submit_directory(root, args.incoming.resolve())))
    elif args.command == "status":
        print(json.dumps(status(root)))
    elif args.command == "review-eval":
        summary, _ = evaluate(args.gold.resolve())
        print(json.dumps(summary))
        if not summary["passed"]:
            raise SystemExit(1)
    else:
        if args.command in ("once", "watch") and min(args.min_new, args.epochs) < 1:
            parser.error("--min-new and --epochs must be positive")
        calibrated = args.command == "watch" or getattr(args, "publish", False)
        if calibrated and not args.review_gold:
            args.review_gold = TEAM_DATA / "review-gold"
        try:
            run(root, args)
        except KeyboardInterrupt:
            return


if __name__ == "__main__":
    main()

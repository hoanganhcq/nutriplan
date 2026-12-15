"""Reconcile validated local rounds with the staging and production channels."""

from ai.src.vision import model_registry as models
from ai.training.learning_dataset import database


def publish_latest(root, registry, contract, gold):
    if not gold["passed"]:
        raise ValueError("Passing live reviewer evidence is required")
    with database(root) as db:
        row = db.execute(
            "SELECT * FROM rounds WHERE state = 'validated' ORDER BY id DESC LIMIT 1"
        ).fetchone()
    if row is None:
        return "awaiting_validated_round"
    if row["review_gold_sha256"] != gold["gold_sha256"]:
        return "awaiting_round_with_review_evidence"
    version = models.version_id(row["weights_hash"])
    current, _ = registry.read_json(models.release_key("production"))
    if (
        current
        and current.get("version") == version
        and current.get("contract") == contract
    ):
        return "published"
    if (
        current
        and current["trained_on"] >= row["day"]
        and current["version"] != version
    ):
        return "production_is_as_recent_or_newer"
    weights = (root / row["weights_path"]).resolve()
    if not weights.is_relative_to(root):
        raise ValueError("Checkpoint must be inside the training workspace")
    release = {
        "version": version,
        "contract": contract,
        "trained_on": row["day"],
        "reference_sha256": row["reference_hash"],
        "new_images": row["new_samples"],
        "baseline_map_50_95": row["baseline_map"],
        "candidate_map_50_95": row["candidate_map"],
        "baseline_recall": row["baseline_recall"],
        "candidate_recall": row["candidate_recall"],
        "review_evaluation": gold,
    }
    models.validate_release(release)
    stage = models.release_key("staging")
    staged, staged_etag = registry.read_json(stage)
    if not staged or (staged.get("version"), staged.get("contract")) != (
        version,
        contract,
    ):
        if (
            staged
            and staged["trained_on"] >= row["day"]
            and staged["version"] != version
        ):
            return "staging_is_as_recent_or_newer"
        registry.upload(weights, version)
        registry.write_json(stage, release, staged_etag)
    return "awaiting_staging_smoke"

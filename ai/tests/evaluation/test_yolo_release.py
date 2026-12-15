import json
from hashlib import sha256

import pytest
from PIL import Image

from ai.src.vision import model_registry as models
from ai.src.vision.http_service import ServingModels
from ai.training import reviewer_evaluation
from ai.training.continuous_yolo import submit_directory
from ai.training.learning_dataset import database
from ai.training.release_yolo import publish_latest


class Registry:
    def __init__(self):
        self.values = {}
        self.weights = {}

    def read_json(self, key):
        return self.values.get(key, (None, None))

    def write_json(self, key, document, etag=None):
        assert etag == self.read_json(key)[1]
        self.values[key] = (document, sha256(json.dumps(document).encode()).hexdigest())

    def upload(self, path, version):
        assert models.checksum(path) == version
        self.weights[version] = path.read_bytes()

    def download(self, version, path):
        path.write_bytes(self.weights[version])


def record_round(root, gold, state, payload=b"trained model"):
    path = root / "model.pt"
    path.write_bytes(payload)
    version = models.checksum(path)
    with database(root) as db:
        db.execute(
            """INSERT INTO rounds (day, state, reference_hash, new_samples,
               weights_path, weights_hash, review_gold_sha256, baseline_map,
               candidate_map, baseline_recall, candidate_recall)
               VALUES (?, ?, ?, 100, ?, ?, ?, .4, .45, .8, .8)""",
            ("2026-12-08", state, "1" * 64, path.name, version, gold),
        )
    return version


def test_staging_smoke_controls_promotion_and_production_swap(monkeypatch, tmp_path):
    registry = Registry()
    staging = ServingModels(registry, "staging")
    production = ServingModels(registry, "production")
    bundled = models.bundled_version()
    gold = {
        "passed": True,
        "gold_sha256": "a" * 64,
        "correct_pairs": 10,
        "invalid_pairs": 10,
        "correct_approvals": 10,
        "invalid_approvals": 0,
    }
    version = record_round(tmp_path, gold["gold_sha256"], "validated")

    def load(package, sha):
        assert models.checksum(package / models.DETECTOR) == sha
        if sha == version and not good:
            raise ValueError("Smoke test failure")
        return f"loaded-{sha}"

    monkeypatch.setattr(staging, "checked_model", load)
    monkeypatch.setattr(production, "checked_model", load)
    good = False
    staging.activate(bundled)
    production.activate(bundled)
    assert (
        publish_latest(tmp_path, registry, staging.contract, gold)
        == "awaiting_staging_smoke"
    )
    assert registry.read_json(models.release_key("production"))[0] is None
    with pytest.raises(ValueError, match="Smoke test failure"):
        staging.refresh()
    assert staging.active[0] == bundled
    production.refresh()
    assert production.active[0] == bundled

    good = True
    staging.refresh()
    assert (
        registry.read_json(models.receipt_key(version, staging.contract))[0]["smoke"]
        == "passed"
    )
    production.refresh()
    assert production.active[0] == version
    assert publish_latest(tmp_path, registry, staging.contract, gold) == "published"

    # A pin overrides the channel. A broken refresh keeps the active model.
    production.pin = bundled
    production.refresh()
    assert production.active[0] == bundled
    production.pin = None
    registry.weights[version] = b"invalid checkpoint"
    with pytest.raises(AssertionError):
        production.refresh()
    assert production.active[0] == bundled


def test_publisher_ignores_unqualified_local_rounds(tmp_path):
    registry = Registry()
    record_round(tmp_path, None, "validated")
    gold = {"passed": True, "gold_sha256": "a" * 64}
    assert (
        publish_latest(tmp_path, registry, "b" * 64, gold)
        == "awaiting_round_with_review_evidence"
    )
    assert not registry.values


def test_reviewer_gold_rejects_any_false_approval(monkeypatch, tmp_path):
    cases = []
    for index in range(20):
        photo, labels = tmp_path / f"{index}.png", tmp_path / f"{index}.txt"
        Image.new("RGB", (10, 10), (index * 10, 20, 30)).save(photo)
        labels.write_text(f"0 0.5 0.5 0.5 .{index + 10}\n", encoding="utf-8")
        cases.append(
            {"image": photo.name, "labels": labels.name, "expected": index < 10}
        )
    (tmp_path / "cases.json").write_text(json.dumps(cases), encoding="utf-8")
    monkeypatch.setattr(reviewer_evaluation, "visual_review", lambda *args: "")
    summary, excluded = reviewer_evaluation.evaluate(tmp_path)
    assert len(excluded) == 20 and summary["invalid_approvals"] == 10
    assert not summary["passed"]


def test_watched_inbox_accepts_complete_team_pairs_once(tmp_path):
    incoming = tmp_path / "incoming"
    image = incoming / "images/team-a/meal.jpg"
    labels = incoming / "labels/team-a/meal.txt"
    image.parent.mkdir(parents=True)
    labels.parent.mkdir(parents=True)
    Image.new("RGB", (10, 10), "black").save(image)
    saved = {}
    workspace = tmp_path / "learning"
    assert submit_directory(workspace, incoming, saved)["submitted"] == 0
    labels.write_text("0 0.5 0.5 0.5 0.5\n", encoding="utf-8")
    assert submit_directory(workspace, incoming, saved)["submitted"] == 1
    assert submit_directory(workspace, incoming, saved) == {
        "submitted": 0,
        "duplicates": 0,
        "invalid": 0,
    }
    assert submit_directory(workspace, incoming, {})["duplicates"] == 1

import json
from collections import Counter

import pytest
from PIL import Image

from ai.training import continuous_yolo as worker
from ai.training import learning_dataset as dataset

LABEL = "0 0.5 0.5 0.5 0.5\n"


def sample(root, name, color):
    photo = root / f"{name}.png"
    labels = root / f"{name}.txt"
    photo.parent.mkdir(parents=True, exist_ok=True)
    Image.new("RGB", (80, 80), color).save(photo)
    labels.write_text(LABEL, encoding="utf-8")
    return photo, labels


def test_visual_gate_discards_the_whole_pair(monkeypatch, tmp_path):
    image, labels = sample(tmp_path, "bad", "red")
    root = tmp_path / "queue"
    first = dataset.submit(root, image, labels)
    assert dataset.submit(root, image, labels)["duplicate"]

    def call(path, payload=None):
        if path == "/props":
            return {"modalities": {"vision": True}}
        parts = payload["messages"][1]["content"]
        assert Counter(part["type"] for part in parts) == {"text": 1, "image_url": 2}
        response = dict.fromkeys(dataset.REVIEW_FLAGS, True)
        response["all_boxes_correct"] = False
        return {"choices": [{"message": {"content": json.dumps(response)}}]}

    monkeypatch.setattr(dataset, "_request", call)
    reviewed = dataset.review_next(root)
    assert reviewed == {
        "id": first["id"], "state": "rejected", "reason": "all_boxes_correct"
    }
    with dataset.database(root) as db:
        row = db.execute("SELECT image, labels FROM samples").fetchone()
        assert row["image"] is None and row["labels"] is None
    assert image.exists() and labels.exists()
    assert dataset.submit(root, image, labels)["state"] == "rejected"
    labels.write_text("0 0.5 0.5 0.625 0.625\n", encoding="utf-8")
    assert not dataset.submit(root, image, labels)["duplicate"]


def test_requires_multimodal_provider_before_approval(monkeypatch, tmp_path):
    image, labels = sample(tmp_path, "pending", "blue")
    root = tmp_path / "queue"
    dataset.submit(root, image, labels)
    monkeypatch.setattr(dataset, "_request", lambda path: {"modalities": {"vision": False}})
    result = dataset.review_next(root)
    assert result["state"] == "pending"
    assert dataset.review_next(root) is None
    assert worker.status(root)["new_approved"] == 0


def reference(root):
    for split, color in zip(worker.SPLITS, ("red", "green", "blue"), strict=True):
        photo, labels = sample(root / "images" / split, split, color)
        target = root / "labels" / split / labels.name
        target.parent.mkdir(parents=True)
        labels.rename(target)
        assert photo.exists()


def test_trains_only_after_threshold_and_uses_fixed_holdout(monkeypatch, tmp_path):
    root = tmp_path / "queue"
    ref = tmp_path / "reference"
    reference(ref)
    monkeypatch.setattr(dataset, "visual_review", lambda *args: "")
    for index, color in enumerate(("grey", "orange"), start=1):
        photo, label = sample(tmp_path, f"accepted-{index}", color)
        dataset.submit(root, photo, label)
        assert dataset.review_next(root)["state"] == "approved"
        if index == 1:
            assert worker.train_if_ready(root, ref, 2, "cpu", 1) == "collecting"

    base = tmp_path / "base.pt"
    base.write_bytes(b"test")
    monkeypatch.setattr(worker, "baseline_weights", lambda *args: base)

    def train(weights, config, run, names, device, epochs):
        assert weights == base and device == "cpu" and epochs == 1
        data = json.loads(config.read_text(encoding="utf-8"))
        assert data["test"] == str(ref / "images/test")
        assert str(ref / "images/train") in data["train"]
        assert len(list(config.parent.glob("labels/train/*.txt"))) == 2
        candidate = run / "best.pt"
        candidate.write_bytes(b"candidate")
        return candidate, (0.41, 0.42, 0.61, 0.61)

    monkeypatch.setattr(worker, "train_and_compare", train)
    assert worker.train_if_ready(root, ref, 2, "cpu", 1) == "validated"
    assert worker.train_if_ready(root, ref, 2, "cpu", 1) == "daily_round_already_started"
    state = worker.status(root)
    assert state["new_approved"] == 0
    assert state["last_round"]["candidate_map"] == pytest.approx(0.42)


def test_rejects_reference_leakage(tmp_path):
    reference(tmp_path)
    shared = tmp_path / "images/val/val.png"
    (tmp_path / "images/test/test.png").write_bytes(shared.read_bytes())
    with pytest.raises(ValueError, match="more than one split"):
        worker.reference_dataset(tmp_path, dataset.taxonomy())

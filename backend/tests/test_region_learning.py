import csv
import json
from contextlib import nullcontext
from io import BytesIO

import pytest
from fastapi.testclient import TestClient
from PIL import Image

from app.core.config import settings
from app.dependencies import get_db
from app.main import app
from app.services import region_learning


def _jpeg(color):
    output = BytesIO()
    image = Image.new("RGB", (60, 40), color)
    exif = Image.Exif()
    exif[274] = 6
    image.save(output, format="JPEG", exif=exif)
    return output.getvalue()


def _read_csv(path):
    with path.open(encoding="utf-8", newline="") as source:
        return list(csv.DictReader(source))


@pytest.mark.integration
@pytest.mark.parametrize("accepted", [True, False])
def test_manual_region_flows_through_csv_and_visual_review(
    monkeypatch, tmp_path, accepted
):
    monkeypatch.setattr(settings, "continuous_learning_enabled", False)
    monkeypatch.setattr(settings, "continuous_learning_dir", str(tmp_path))
    monkeypatch.setattr(settings, "vision_mock_detections", "[]")
    db = next(app.dependency_overrides[get_db]())
    monkeypatch.setattr(region_learning, "get_connection", lambda: nullcontext(db))
    dish_id = db.execute(
        """INSERT INTO FOOD_ITEM (name, category, kcal_per_100g, protein_per_100g,
                  carb_per_100g, fat_per_100g, source_name, source_url)
           VALUES (%s, 'dish', 100, 4, 20, 1, 'Test source', 'https://example.test')""",
        ("Phở, tái",),
    ).lastrowid
    original, other = _jpeg("red"), _jpeg("green")
    bbox = [0.1, 0.2, 0.9, 0.8]

    with TestClient(app) as client:
        # Drive the worker explicitly to check each durable stage.
        monkeypatch.setattr(settings, "continuous_learning_enabled", True)
        session = client.post("/sessions").json()
        headers = {"Authorization": f"Bearer {session['token']}"}
        household = client.post(
            "/households", headers=headers, json={"name": "Region learning test"}
        ).json()["household_id"]
        draft = client.post(
            "/meals/analyze",
            headers=headers,
            data={"householdId": str(household)},
            files=[
                ("images", ("first.jpg", other, "image/jpeg")),
                ("images", ("second.jpg", original, "image/jpeg")),
            ],
        )
        assert draft.status_code == 201, draft.text
        meal = draft.json()["data"]
        region_url = f"/meals/{meal['mealId']}/items/region"
        item = {
            "dishId": dish_id,
            "grams": 125,
            "confirmWeight": True,
            "expectedRevision": meal["revision"],
            "region": {"imageIndex": 1, "bbox": bbox},
        }

        def save(image):
            return client.post(
                region_url,
                headers=headers,
                data={"item": json.dumps(item)},
                files={"image": ("second.jpg", image, "image/jpeg")},
            )

        mismatch = save(other)
        assert mismatch.status_code == 422, mismatch.text
        assert mismatch.json()["error"]["code"] == "MEAL_IMAGE_MISMATCH"
        assert not region_learning.review_one()

        saved = save(original)
        assert saved.status_code == 201, saved.text
        updated = saved.json()["data"]
        assert updated["items"][0]["regions"] == [item["region"]]
        item["expectedRevision"] = updated["revision"]
        assert save(original).status_code == 201  # Repeated annotation is deduplicated.

    raw_csv = tmp_path / "continue_learning_raw.csv"
    approved_csv = tmp_path / "continue_learning.csv"
    assert region_learning.review_one()
    (pending,) = _read_csv(raw_csv)
    assert pending["review_status"] == "pending"
    assert pending["dish_name"] == "Phở, tái"
    assert pending["image_index"] == "1"
    assert (pending["image_width"], pending["image_height"]) == ("40", "60")
    assert [float(pending[key]) for key in region_learning.BBOX_FIELDS] == bbox
    assert _read_csv(approved_csv) == []

    decisions = iter(["true", accepted])

    def reviewer_request(path, payload=None):
        if path == "/props":
            return {"modalities": {"vision": True}}
        assert path == "/v1/chat/completions"
        assert payload["model"] == "nutriplan-yolo-review"
        parts = payload["messages"][1]["content"]
        assert json.loads(parts[0]["text"]) == {"dish_name": "Phở, tái"}
        assert [part["type"] for part in parts] == ["text", "image_url", "image_url"]
        decision = {"food_only": True, "label_and_box_correct": next(decisions)}
        return {"choices": [{"message": {"content": json.dumps(decision)}}]}

    monkeypatch.setattr(region_learning._reviewer(), "request", reviewer_request)
    assert region_learning.review_one()  # A non-boolean decision is invalid.
    assert not region_learning.review_one()  # Wait for the retry window.
    assert _read_csv(approved_csv) == []
    db.execute(
        "UPDATE CONTINUOUS_LEARNING_LABEL SET review_after = UTC_TIMESTAMP() "
        "WHERE sample_id = %s",
        (pending["sample_id"],),
    )
    assert region_learning.review_one()
    assert region_learning.review_one()
    assert not region_learning.review_one()

    (reviewed,) = _read_csv(raw_csv)
    assert reviewed["review_model"] == "nutriplan-yolo-review"
    assert reviewed["review_status"] == ("approved" if accepted else "rejected")
    assert _read_csv(approved_csv) == ([reviewed] if accepted else [])
    if accepted:
        with Image.open(tmp_path / reviewed["image_relpath"]) as cleaned:
            assert cleaned.size == (40, 60)
            assert not cleaned.getexif()
    else:
        assert reviewed["review_reason"] == "label_and_box_correct"
        assert not (tmp_path / "region_images").exists()

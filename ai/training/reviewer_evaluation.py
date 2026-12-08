"""Evaluate the live visual reviewer on a small, independently verified set."""

import json
import time
from collections import Counter
from hashlib import sha256

from ai.src.vision.model_registry import MIN_REVIEW_OUTCOME, reviewer_passes
from ai.training.learning_dataset import (
    image_bytes,
    image_hash,
    normalized_image,
    taxonomy,
    visual_review,
)


def evaluate(root):
    names = taxonomy()
    cases = json.loads((root / "cases.json").read_text(encoding="utf-8"))
    if not isinstance(cases, list):
        raise ValueError("Expected a list of reviewer cases")
    samples = []
    manifest = sha256()
    counts = Counter()
    for case in cases:
        image, labels = ((root / case[key]).resolve() for key in ("image", "labels"))
        expected = case["expected"]
        if type(expected) is not bool or not all(
            path.is_relative_to(root) and path.is_file() for path in (image, labels)
        ):
            raise ValueError(
                "Each reviewer case needs local files and a boolean expected outcome"
            )
        photo = normalized_image(image)
        annotation = labels.read_text(encoding="utf-8-sig")
        fingerprint = image_hash(photo)
        samples.append((photo, annotation, expected, fingerprint))
        counts[expected] += 1
        manifest.update(
            f"{fingerprint}:{sha256(annotation.encode()).hexdigest()}:{expected}\n".encode()
        )
    if min(counts[True], counts[False]) < MIN_REVIEW_OUTCOME:
        raise ValueError(
            "Provide at least 10 independent correct and 10 incorrect reviewer cases"
        )
    excluded = {item[3] for item in samples}
    if len(excluded) != len(samples):
        raise ValueError("Reviewer cases must use distinct images")
    matches = Counter()
    timings = []
    for photo, annotation, expected, _ in samples:
        started = time.perf_counter()
        approved = not visual_review(image_bytes(photo), annotation, names)
        timings.append(time.perf_counter() - started)
        if approved is expected:
            matches[expected] += 1
    summary = {
        "gold_sha256": manifest.hexdigest(),
        "correct_pairs": counts[True],
        "invalid_pairs": counts[False],
        "correct_approvals": matches[True],
        "invalid_approvals": counts[False] - matches[False],
        "p95_seconds": round(sorted(timings)[(95 * len(timings) + 99) // 100 - 1], 3),
    }
    summary["passed"] = reviewer_passes(
        counts[True], counts[False], matches[True], summary["invalid_approvals"]
    )
    return summary, excluded

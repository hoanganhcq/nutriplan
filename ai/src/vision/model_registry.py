"""Versioned detector artifacts shared by the trainer and inference services."""

import json
import os
import re
from contextlib import closing
from datetime import date
from hashlib import file_digest, sha256
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
PACKAGE = ROOT / "ai/models/vietfood"
FIXTURE = ROOT / "tests/fixtures/vietfood_demo.jpg"
DETECTOR = "models/food_detector.pt"
MAX_WEIGHTS_BYTES = 512 * 1024 * 1024
MIN_MAP_GAIN = 0.002
MAX_RECALL_LOSS = 0.01
MIN_REVIEW_OUTCOME = 10


def improves(metrics):
    if not all(type(value) in {int, float} and 0 <= value <= 1 for value in metrics):
        return False
    base_map, candidate_map, base_recall, candidate_recall = metrics
    return (
        candidate_map >= base_map + MIN_MAP_GAIN
        and candidate_recall >= base_recall - MAX_RECALL_LOSS
    )


def reviewer_passes(good, bad, true_approvals, false_approvals):
    return (
        all(
            type(value) is int for value in (good, bad, true_approvals, false_approvals)
        )
        and bad >= MIN_REVIEW_OUTCOME
        and good >= MIN_REVIEW_OUTCOME
        and true_approvals <= good
        and true_approvals * 5 >= good * 4
        and false_approvals == 0
    )


def validate_release(release):
    version_id(release["reference_sha256"])
    date.fromisoformat(release["trained_on"])
    gold = release["review_evaluation"]
    version_id(gold["gold_sha256"])
    if not reviewer_passes(
        gold["correct_pairs"],
        gold["invalid_pairs"],
        gold["correct_approvals"],
        gold["invalid_approvals"],
    ):
        raise ValueError("Release lacks passing reviewer evidence")
    if not improves(
        tuple(
            release[key]
            for key in (
                "baseline_map_50_95",
                "candidate_map_50_95",
                "baseline_recall",
                "candidate_recall",
            )
        )
    ):
        raise ValueError("Release does not meet the holdout improvement thresholds")


def checksum(path):
    with path.open("rb") as stream:
        return file_digest(stream, "sha256").hexdigest()


def bundled_version():
    manifest = json.loads((PACKAGE / "manifest.json").read_text(encoding="utf-8"))
    return next(
        entry["sha256"] for entry in manifest["files"] if entry["path"] == DETECTOR
    )


def serving_contract():
    paths = [
        PACKAGE / "classes.json",
        PACKAGE / "config.json",
        FIXTURE,
        PACKAGE / "models/portion_foodcnn_v2.pt",
        ROOT / "data/knowledge_base/vietfood/data/model_mapping.json",
        *[
            Path(__file__).with_name(name)
            for name in (
                "vietfood_adapter.py",
                "response.schema.json",
                "http_service.py",
            )
        ],
    ]
    # Normalize text so the Windows checkout and the Linux image agree.
    digest = sha256()
    for path in paths:
        data = path.read_bytes()
        if path.suffix in {".json", ".py"}:
            data = data.replace(b"\r\n", b"\n")
        digest.update(sha256(data).digest())
    return digest.hexdigest()


def version_id(value):
    if not isinstance(value, str) or not re.fullmatch(r"[0-9a-f]{64}", value):
        raise ValueError("Expected a SHA-256 model version")
    return value


def artifact(version):
    return f"vietfood/checkpoints/{version_id(version)}.pt"


def release_key(channel):
    if channel not in {"staging", "production"}:
        raise ValueError("Expected staging or production channel")
    return f"vietfood/channels/{channel}.json"


def receipt_key(version, contract):
    return f"vietfood/staging-ready/{version_id(contract)}/{version_id(version)}.json"


def missing(exc):
    return str(getattr(exc, "response", {}).get("Error", {}).get("Code")) in {
        "404",
        "NoSuchKey",
        "NotFound",
    }


class Registry:
    def __init__(self, client, bucket):
        self.client = client
        self.bucket = bucket

    @classmethod
    def from_environment(cls):
        import boto3
        from botocore.config import Config

        endpoint = os.environ["YOLO_REGISTRY_ENDPOINT"]
        if not endpoint.startswith("https://"):
            raise ValueError("Use an HTTPS object-storage endpoint")
        client = boto3.client(
            "s3",
            endpoint_url=endpoint,
            region_name=os.environ.get("AWS_DEFAULT_REGION", "auto"),
            config=Config(
                s3={
                    "addressing_style": os.environ.get(
                        "YOLO_REGISTRY_ADDRESSING", "auto"
                    )
                },
                connect_timeout=5,
                read_timeout=30,
                request_checksum_calculation="when_required",
                response_checksum_validation="when_required",
                retries={"max_attempts": 2, "mode": "standard"},
            ),
        )
        return cls(client, os.environ["YOLO_REGISTRY_BUCKET"])

    def read_json(self, key):
        try:
            result = self.client.get_object(Bucket=self.bucket, Key=key)
        except self.client.exceptions.ClientError as exc:
            if missing(exc):
                return None, None
            raise
        with closing(result["Body"]) as body:
            data = body.read(16385)
        document = json.loads(data) if len(data) <= 16384 else None
        if not isinstance(document, dict):
            raise ValueError("Invalid registry document")
        return document, result["ETag"]

    def write_json(self, key, document, etag=None):
        condition = {"IfMatch": etag} if etag else {"IfNoneMatch": "*"}
        self.client.put_object(
            Bucket=self.bucket,
            Key=key,
            Body=json.dumps(document, allow_nan=False).encode(),
            ContentType="application/json",
            **condition,
        )

    def upload(self, path, version):
        if (
            not 0 < path.stat().st_size <= MAX_WEIGHTS_BYTES
            or checksum(path) != version
        ):
            raise ValueError("Checkpoint size or SHA-256 mismatch")
        with path.open("rb") as stream:
            try:
                self.client.put_object(
                    Bucket=self.bucket,
                    Key=artifact(version),
                    Body=stream,
                    IfNoneMatch="*",
                )
            except self.client.exceptions.ClientError as exc:
                if exc.response["ResponseMetadata"]["HTTPStatusCode"] != 412:
                    raise

    def download(self, version, path):
        result = self.client.get_object(Bucket=self.bucket, Key=artifact(version))
        with closing(result["Body"]) as source, path.open("wb") as target:
            if not 0 < result["ContentLength"] <= MAX_WEIGHTS_BYTES:
                raise ValueError("Unexpected checkpoint size")
            digest = sha256()
            total = 0
            for block in iter(lambda: source.read(1024 * 1024), b""):
                total += len(block)
                if total > result["ContentLength"]:
                    raise ValueError("Checkpoint exceeded declared size")
                target.write(block)
                digest.update(block)
            if total != result["ContentLength"] or digest.hexdigest() != version:
                raise ValueError(
                    "Downloaded checkpoint is incomplete or has a mismatched SHA-256"
                )

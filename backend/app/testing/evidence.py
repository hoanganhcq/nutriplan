"""Read existing, versioned measurements without promoting them to release proof."""

import csv
import math
from operator import eq, ge, le, lt

from app.testing.execution import read_dataset_card
from app.testing.registry import BENCHMARK_METRICS, GATES, NODES, QA_ARCHITECTURE, ROOT
from app.testing.runner import node_history, overall_status

REPORTS = ROOT / "docs/reports/vietfood"
COMPARE = {">=": ge, "<=": le, "==": eq, "<": lt}


def _archived_vision():
    result = {}
    try:
        with (REPORTS / "detection_metrics.csv").open(
            encoding="utf-8", newline=""
        ) as file:
            detector = next(
                row
                for row in csv.DictReader(file)
                if row["metric"] == "detection_box_IoU05" and row["group"] == "all_test"
            )
            result.update(
                archived_precision=float(detector["precision"]) * 100,
                archived_recall=float(detector["recall"]) * 100,
            )
        with (REPORTS / "portion_metrics.csv").open(
            encoding="utf-8", newline=""
        ) as file:
            portion = next(
                row
                for row in csv.DictReader(file)
                if row["model"] == "selected_V2_candidate"
            )
            result["archived_mae"] = float(portion["MAE_g"])
    except (OSError, KeyError, StopIteration, ValueError):
        pass
    return {key: value for key, value in result.items() if math.isfinite(value)}


def _system_metrics(results):
    metrics = dict(results.get("benchmark-D", {}).get("metrics", {}))
    proxy = results.get("proxy_security", {}).get("counts", {})
    if proxy and sum(proxy.values()):
        metrics["proxy_pass_rate"] = 100 * proxy["passed"] / sum(proxy.values())
    migration = results.get("mysql_migration", {}).get("status")
    if migration in ("passed", "failed"):
        metrics["mysql_idempotent"] = int(migration == "passed")
    return metrics


def _provider_trend(provider, measured):
    points = []
    for entry in reversed(measured[:10]):
        counts = entry["providers"]
        if total := sum(counts.values()):
            points.append(
                {
                    "at": entry["started_at"],
                    "value": 100 * counts.get(provider, 0) / total,
                }
            )
    return points


def benchmark_result(identifier, runs, blocked):
    node = NODES[f"benchmark-{identifier}"]
    history = node_history(runs, node.id)
    current = {}
    providers = {}
    measured = []
    if identifier == "D":
        measured = [
            {
                "started_at": run["started_at"],
                "metrics": _system_metrics(run["results"]),
                "providers": run["results"].get(node.id, {}).get("providers", {}),
            }
            for run in runs
            if run["target"] == node.id
        ]
        current = measured[0]["metrics"].copy() if measured else {}
        card = read_dataset_card()
        current.update(card.get("metrics", {}))
        providers = card.get("providers", {})
    archived = _archived_vision() if identifier == "A" else {}
    metrics = []
    for key, label, operator, threshold in BENCHMARK_METRICS[identifier]:
        value = current.get(key)
        metrics.append(
            {
                "id": key,
                "title_vi": label,
                "value": value if value is not None else archived.get(key),
                "archived": key in archived and value is None,
                "gate": [operator, threshold] if operator else None,
                "passed": COMPARE[operator](value, threshold)
                if operator and value is not None
                else None,
                "trend": [
                    {"at": entry["started_at"], "value": entry["metrics"][key]}
                    for entry in reversed(measured[:10])
                    if key in entry["metrics"]
                ],
            }
        )
    checks = [metric["passed"] for metric in metrics if metric["gate"]]
    status = "passed" if all(checks) else "failed" if False in checks else "blocked"
    active = next(
        (
            run
            for run in runs
            if run["status"] == "running" and run["target"] == node.id
        ),
        None,
    )
    return {
        "id": identifier,
        "target": node.id,
        "title_vi": node.title_vi,
        "description_vi": node.description_vi,
        "source": node.file_path,
        "status": "running" if active else status,
        "runnable": identifier == "D",
        "blocked_reason": blocked,
        "latest_run_id": history[0]["run_id"] if history else None,
        "metrics": metrics,
        "providers": providers,
        "provider_trends": {key: _provider_trend(key, measured) for key in providers},
        "threshold_source": QA_ARCHITECTURE,
    }


def release_gate(runs, blockers):
    stages = []
    run = next((row for row in runs if row["target"] in {"all", "release-gate"}), None)
    results = run["results"] if run else {}
    for stage_id, title, nodes in GATES:
        evidence = [
            results.get(
                node, {"status": "blocked" if blockers.get(node) else "not_run"}
            )
            for node in nodes
        ]
        stages.append(
            {
                "id": stage_id,
                "title_vi": title,
                "nodes": nodes,
                "status": overall_status(evidence),
                "reasons": [blockers[node] for node in nodes if blockers.get(node)],
            }
        )
    return {
        "passed": all(stage["status"] == "passed" for stage in stages),
        "source": QA_ARCHITECTURE,
        "target": "release-gate",
        "run_id": run["run_id"] if run else None,
        "stages": stages,
        "violations": [stage["id"] for stage in stages if stage["status"] != "passed"],
    }

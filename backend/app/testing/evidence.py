"""Summarize the release checks from one recorded test run."""

from app.testing.registry import GATES, QA_ARCHITECTURE
from app.testing.runner import overall_status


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

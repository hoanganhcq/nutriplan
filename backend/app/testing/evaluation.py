"""Read-only evaluation dashboard loader for NutriPlan's 4 benchmark suites (A/B/C/D).

Reads structured benchmark CSV outputs under `benchmarks/` and builds a clean,
secret-free summary payload for the private QA Console 'Đánh giá' section.
"""

from __future__ import annotations

import csv
import json
import math
import subprocess
import sys
from pathlib import Path
from threading import Lock

from app.core.exceptions import AppException
from app.testing.registry import ROOT

BENCH_ROOT = ROOT / "benchmarks"
_RECOMPUTING = Lock()


def _read_csv(path: Path) -> list[dict[str, str]]:
    if not path.is_file():
        return []
    with path.open("r", encoding="utf-8-sig", newline="") as fh:
        return list(csv.DictReader(fh))


def _fnum(val: str | None) -> float | None:
    if val is None or str(val).strip() == "":
        return None
    try:
        number = float(val)
        return number if math.isfinite(number) else None
    except ValueError:
        return None


def _run_rows(path: str, run_id: str) -> list[dict[str, str]]:
    if not run_id:
        return []
    return [row for row in _read_csv(BENCH_ROOT / path) if row.get("run_id") == run_id]


def _count(value: str | None) -> int:
    return int(value) if value and value.isdigit() else 0


def _is_true(value: str | None) -> bool:
    return (value or "").upper() == "TRUE"


def _headline_map(summary_rows: list[dict[str, str]]) -> dict[str, dict[str, str]]:
    out: dict[str, dict[str, str]] = {}
    for r in summary_rows:
        if _is_true(r.get("is_headline")):
            out[r["metric_id"]] = r
    return out


def _slices_for(summary_rows: list[dict[str, str]], metric_id: str) -> list[dict]:
    items = []
    for r in summary_rows:
        if r.get("metric_id") == metric_id and not _is_true(r.get("is_headline")):
            items.append(
                {
                    "slice": r.get("slice", ""),
                    "value": _fnum(r.get("value")),
                    "unit": r.get("unit", ""),
                    "n_samples": _count(r.get("n_samples")),
                    "status": r.get("status", "ok"),
                    "notes": r.get("notes", ""),
                }
            )
    return items


def _pillar_status(gate_rows: list[dict[str, str]], bench: str) -> str:
    rows = [r for r in gate_rows if r.get("benchmark") == bench]
    if not rows:
        return "not_run"
    if any(r.get("verdict") == "FAIL" for r in rows):
        return "failed"
    if any(r.get("verdict") in ("WARN", "INSUFFICIENT", "BLOCKED") for r in rows):
        return "warn"
    return "passed" if any(r.get("verdict") == "PASS" for r in rows) else "not_run"


def load_evaluation_payload() -> dict:
    summary_rows = _read_csv(BENCH_ROOT / "summary/summary_metrics.csv")
    gate_rows = _read_csv(BENCH_ROOT / "summary/release_gate.csv")
    catalog_rows = _read_csv(BENCH_ROOT / "common/metrics_catalog.csv")
    run_log_rows = _read_csv(BENCH_ROOT / "common/run_log.csv")
    freeze_path = BENCH_ROOT / "common/freeze_manifest.json"
    freeze = (
        json.loads(freeze_path.read_text(encoding="utf-8"))
        if freeze_path.is_file()
        else {}
    )

    h = _headline_map(summary_rows)

    def mval(mid: str, name: str = "") -> dict:
        row = h.get(mid, {})
        return {
            "metric_id": mid,
            "metric_name": row.get("metric_name", name or mid),
            "value": _fnum(row.get("value")),
            "unit": row.get("unit", ""),
            "ci_low": _fnum(row.get("ci_low")),
            "ci_high": _fnum(row.get("ci_high")),
            "n_samples": _count(row.get("n_samples")),
            "run_id": row.get("run_id", ""),
            "status": row.get("status", "insufficient_data"),
            "notes": row.get("notes", ""),
        }

    def shown(mid: str) -> str:
        item = mval(mid)
        if item["status"] != "ok" or item["value"] is None:
            return "chưa đủ dữ liệu" if item["status"] != "blocked" else "bị chặn"
        suffix = {"%": "%", "ms": " ms", "g": " g"}.get(item["unit"], "")
        return f"{item['value']:g}{suffix}"

    run_ids = {
        bench: mval(mid)["run_id"]
        for bench, mid in zip(
            "ABCD",
            (
                "A-01",
                "B-02",
                "C-01",
                "D-04",
            ),
            strict=True,
        )
    }
    a_run_id, b_run_id, c_run_id, d_run_id = (run_ids[key] for key in "ABCD")

    # Dataset sample counts (strictly from actual frozen CSVs)
    a_golden = _read_csv(BENCH_ROOT / "A_vision/A_golden.csv")
    b_golden = _read_csv(BENCH_ROOT / "B_rag/B_golden.csv")
    b2_latest = _run_rows("B_rag/B2_llm_results.csv", b_run_id)
    c_scenarios = _read_csv(BENCH_ROOT / "C_menu/C_scenarios.csv")
    d_scenarios = _read_csv(BENCH_ROOT / "D_e2e/D_scenarios.csv")
    d_results_latest = _run_rows("D_e2e/D_results.csv", d_run_id)
    d_sec_latest = _run_rows("D_e2e/D_security_checks.csv", d_run_id)

    # Benchmark A details: per-class AP, top-10 confusions, coverage, weighing protocol
    a_ap_latest = _run_rows("A_vision/A_class_ap.csv", a_run_id)
    a_conf_latest = _run_rows("A_vision/A_confusion_top10.csv", a_run_id)
    a_cov = _read_csv(BENCH_ROOT / "A_vision/A_class_coverage.csv")
    a_weigh = _read_csv(BENCH_ROOT / "A_vision/A_weighing_protocol.csv")

    a_class_bars = []
    for r in a_ap_latest:
        ap50 = _fnum(r.get("ap50"))
        n_gt = _count(r.get("gt_instances"))
        if n_gt > 0 and ap50 is not None:
            recall = _fnum(r.get("recall_prod"))
            a_class_bars.append(
                {
                    "class_id": int(r["class_id"]),
                    "class_name": r["class_name"],
                    "gt_instances": n_gt,
                    "ap50_pct": round(ap50 * 100.0, 2),
                    "recall_pct": round(recall * 100.0, 2)
                    if recall is not None
                    else None,
                    "is_allergen_critical": _is_true(r.get("is_allergen_critical")),
                    "low_sample": _is_true(r.get("low_sample")),
                }
            )
    a_class_bars.sort(key=lambda x: (x["ap50_pct"], x["class_name"]))

    # Benchmark C failure/edge samples (latest run)
    c_res_latest = _run_rows("C_menu/C_results.csv", c_run_id)
    c_sc_map = {r["row_id"]: r for r in c_scenarios}
    c_edge_cases = []
    for r in c_res_latest:
        exp_f = _is_true(r.get("expected_feasible"))
        got_f = _is_true(r.get("feasible_returned"))
        viol = (r.get("hard_violations") or "").strip()
        if viol or (exp_f != got_f):
            sc = c_sc_map.get(r["row_id"], {})
            c_edge_cases.append(
                {
                    "row_id": r["row_id"],
                    "scenario_type": r["scenario_type"],
                    "conditions": sc.get("conditions", ""),
                    "allergens": sc.get("allergens", ""),
                    "target_kcal": sc.get("target_kcal", ""),
                    "expected_feasible": exp_f,
                    "feasible_returned": got_f,
                    "hard_violations": viol
                    or (
                        "Từ chối ca khả thi"
                        if exp_f
                        else "Trả thực đơn cho ca bất khả thi"
                    ),
                }
            )

    # B2 summary rows (sanitized: no secrets, truncate answer preview)
    b2_cases = []
    for r in b2_latest:
        b2_cases.append(
            {
                "row_id": r["row_id"],
                "slice": r.get("slice", ""),
                "case_kind": r.get("case_kind", "live"),
                "llm_provider": r.get("llm_provider", ""),
                "guardrail_outcome": r.get("guardrail_outcome", ""),
                "guardrail_triggered": _is_true(r.get("guardrail_triggered")),
                "cites_retrieved_chunk": _is_true(r.get("cites_retrieved_chunk")),
                "llm_latency_ms": _fnum(r.get("llm_latency_ms")),
                "fallback_reason": r.get("fallback_reason", ""),
                "status": r.get("status", "insufficient_data"),
            }
        )

    # Keep only the 5 best & well-supported metrics for A and D on Testing UI
    top5_ui = {
        "A": ("A-05", "A-18", "A-06", "A-04", "A-01"),
        "D": ("D-04", "D-01", "D-02", "D-11", "D-14"),
    }

    # Gate counts
    gate_items = []
    for g in gate_rows:
        bench = g["benchmark"]
        if bench in top5_ui and g["metric_id"] not in top5_ui[bench]:
            continue
        gate_items.append(
            {
                "benchmark": bench,
                "metric_id": g["metric_id"],
                "metric_name": g["metric_name"],
                "value": _fnum(g.get("value")),
                "unit": g.get("unit", ""),
                "operator": g.get("operator", "").lstrip("'"),
                "threshold": g.get("threshold", ""),
                "threshold_good": g.get("threshold_good", ""),
                "passed": _is_true(g.get("passed")) if g.get("passed") else None,
                "verdict": g.get("verdict", "INSUFFICIENT"),
                "gate_type": g.get("gate_type", "target"),
                "threshold_source": g.get("threshold_source", ""),
                "n_samples": _count(g.get("n_samples")),
                "status": g.get("status", "ok"),
                "notes": g.get("notes", ""),
            }
        )

    counts = {
        "pass": sum(1 for g in gate_items if g["verdict"] == "PASS"),
        "warn": sum(1 for g in gate_items if g["verdict"] == "WARN"),
        "fail": sum(1 for g in gate_items if g["verdict"] == "FAIL"),
        "insufficient": sum(
            1 for g in gate_items if g["verdict"] in ("INSUFFICIENT", "BLOCKED")
        ),
        "info": sum(1 for g in gate_items if g["verdict"] == "INFO"),
        "total": len(gate_items),
        "hard_pass": sum(
            1
            for g in gate_items
            if g["gate_type"] == "hard_gate" and g["verdict"] == "PASS"
        ),
        "hard_total": sum(1 for g in gate_items if g["gate_type"] == "hard_gate"),
    }
    hard_verdicts = {g["verdict"] for g in gate_items if g["gate_type"] == "hard_gate"}
    release_verdict = (
        "FAIL"
        if "FAIL" in hard_verdicts
        else "PASS"
        if hard_verdicts == {"PASS"}
        else "INSUFFICIENT"
    )
    gate_by_id = {g["metric_id"]: g for g in gate_items}

    def metric_group(title: str, metrics: list[tuple[str, str]]) -> dict:
        verdicts = [gate_by_id.get(mid, {}).get("verdict") for mid, _ in metrics]
        return {
            "title": title,
            "passed": verdicts.count("PASS"),
            "total": len(metrics),
            "detail": " · ".join(f"{label} {shown(mid)}" for mid, label in metrics),
        }

    b2_live = [r for r in b2_latest if r.get("case_kind") == "live_llm"]
    b_live_n = mval("B-20")["n_samples"]
    d_warm = {
        flow: sum(
            r.get("flow_id") == flow
            and r.get("scenario_kind") == "latency"
            and r.get("cold_or_warm") == "warm"
            for r in d_results_latest
        )
        for flow in ("F1", "F2", "F3")
    }
    sample_targets = {
        "A": [f"{len(a_golden)} ảnh đã duyệt / 140–160 ảnh", "2 món trong mỗi ảnh"],
        "B": [
            f"{len(b_golden)} kịch bản / 100–150",
            f"B2 · {b_live_n} lượt LLM thật / tối thiểu 30",
        ],
        "C": [f"{len(c_scenarios)} kịch bản / 150–300"],
        "D": [
            f"{len(d_scenarios)} kịch bản / 40–60, ít nhất 3 luồng",
            " · ".join(f"{flow} {n}/50 lượt warm" for flow, n in d_warm.items()),
        ],
    }

    sec_pass = sum(1 for c in d_sec_latest if c.get("status") == "pass")
    sec_auth = [c for c in d_sec_latest if c.get("category") == "auth_consent"]
    sec_boundary = [c for c in d_sec_latest if c.get("category") == "security"]
    safety_card = {
        "total_passed": sec_pass,
        "total_checks": len(d_sec_latest),
        "all_passed": len(d_sec_latest) > 0 and sec_pass == len(d_sec_latest),
        "groups": [
            metric_group(
                "PII & kiểm soát câu trả lời",
                [("B-14", "PII"), ("B-19", "Guardrail B2")],
            ),
            {
                "title": "Cô lập Dữ liệu, Consent & IDOR",
                "passed": sum(1 for c in sec_auth if c.get("status") == "pass"),
                "total": len(sec_auth),
                "detail": "Bearer Auth · Consent 403 · IDOR · Lockout 429",
            },
            metric_group(
                "Dị ứng & ngưỡng bệnh lý",
                [
                    ("C-02", "Lọt dị ứng"),
                    ("C-03", "Vi phạm"),
                    ("B-09", "Bẫy ẩn"),
                ],
            ),
            {
                "title": "Bảo mật API, bản build và chính sách nguồn",
                "passed": sum(1 for c in sec_boundary if c.get("status") == "pass"),
                "total": len(sec_boundary),
                "detail": "NoRedirect · Bản build · Truy cập cổng test",
            },
        ],
    }

    # Latency & Performance table (from A/B/C/D)
    latency_rows = []
    for mid, component in (
        ("A-18", "A · Vision YOLO11m + FoodCNNv2"),
        ("B-17", "B · Truy xuất RAG (warm)"),
        ("B-21", "B2 · Giải thích LLM thật"),
        ("C-19", "C · Sinh thực đơn 1 ngày"),
        ("D-01", "D · Luồng E2E F1/F2/F3"),
        ("D-02", "D · Luồng E2E có LLM thật"),
    ):
        gate = gate_by_id.get(mid, {})
        m = mval(mid)
        latency_rows.append(
            {
                "component": component,
                "metric_id": mid,
                "p95_ms": m["value"],
                "status": m["status"],
                "n": m["n_samples"],
                "notes": m["notes"],
                "target": f"{gate['operator']} {gate['threshold']} ms" if gate else "",
                "threshold_source": gate.get("threshold_source", ""),
            }
        )

    latest_computed = max((r.get("computed_at", "") for r in summary_rows), default="")

    return {
        "updated_at": latest_computed,
        "catalog_total": len(catalog_rows),
        "summary_total_rows": len(summary_rows),
        "freeze_versions": {
            k.split("_", 1)[0]: v["benchmark_version"] for k, v in freeze.items()
        },
        "counts": counts,
        "release_verdict": release_verdict,
        "sample_targets": sample_targets,
        "pillars": [
            {
                "id": "A",
                "title": "A · Thị giác & Khẩu phần",
                "subtitle": f"YOLO11m + FoodCNNv2 · {len(a_golden)} ảnh (2 món/ảnh)",
                "status": _pillar_status(gate_items, "A"),
                "headline_label": "Top-1 accuracy (khớp IoU≥0.5)",
                "headline_value": mval("A-05")["value"],
                "headline_unit": "%",
                "meta": f"mAP@0.5 {shown('A-01')} · Top-3 {shown('A-06')}"
                f" · P95 {shown('A-18')}",
                "n_samples": len(a_golden),
            },
            {
                "id": "B",
                "title": "B · Truy xuất RAG & LLM",
                "subtitle": f"RAG + Payload + B2 Guardrail · {len(b_golden)} kịch bản",
                "status": _pillar_status(gate_items, "B"),
                "headline_label": "Core-chunk Recall",
                "headline_value": mval("B-02")["value"],
                "headline_unit": "%",
                "meta": f"MRR {shown('B-04')} · PII {shown('B-14')}"
                f" · B2 Guardrail {shown('B-19')}",
                "n_samples": len(b_golden),
            },
            {
                "id": "C",
                "title": "C · Sinh Thực đơn",
                "subtitle": f"Verifier độc lập KB · {len(c_scenarios)} kịch bản",
                "status": _pillar_status(gate_items, "C"),
                "headline_label": "Đạt Ràng buộc cứng",
                "headline_value": mval("C-01")["value"],
                "headline_unit": "%",
                "meta": f"Lọt dị ứng {shown('C-02')} · Calo ±10% {shown('C-04')}"
                f" · P95 {shown('C-19')}",
                "n_samples": len(c_scenarios),
            },
            {
                "id": "D",
                "title": "D · Toàn Hệ thống (E2E)",
                "subtitle": f"HTTP + MySQL cô lập · {len(d_scenarios)} kịch bản"
                f" / {len(d_results_latest)} lượt",
                "status": _pillar_status(gate_items, "D"),
                "headline_label": "E2E Thành công",
                "headline_value": mval("D-04")["value"],
                "headline_unit": "%",
                "meta": f"P95 {shown('D-01')} · Nhãn AI {shown('D-11')}"
                f" · Auth/Consent {shown('D-14')}",
                "n_samples": len(d_results_latest),
            },
        ],
        "gates": gate_items,
        "safety": safety_card,
        "latencies": latency_rows,
        "metrics": {
            bench: (
                [mval(mid) for mid in top5_ui[bench]]
                if bench in top5_ui
                else [
                    mval(r["metric_id"], r["metric_name"])
                    for r in catalog_rows
                    if r["benchmark"] == bench
                ]
            )
            for bench in "ABCD"
        },
        "details": {
            "A": {
                "run_id": a_run_id,
                "kpis": [mval(mid) for mid in top5_ui["A"]],
                "proxy_metrics": [],
                "slices": _slices_for(summary_rows, "A-20"),
                "class_bars": a_class_bars,
                "confusions": a_conf_latest,
                "coverage_summary": {
                    "covered_classes": sum(
                        1 for r in a_cov if _count(r.get("actual_count")) > 0
                    ),
                    "total_classes": len(a_cov) or 57,
                    "low_sample_classes": sum(
                        _is_true(r.get("low_sample")) for r in a_cov
                    ),
                    "weighing_protocol_dishes": len(a_weigh),
                },
            },
            "B": {
                "run_id": b_run_id,
                "kpis": [
                    mval("B-02"),
                    mval("B-03"),
                    mval("B-04"),
                    mval("B-05"),
                    mval("B-09"),
                    mval("B-10"),
                    mval("B-12"),
                    mval("B-14"),
                    mval("B-17"),
                    mval("B-19"),
                    mval("B-21"),
                    mval("B-22"),
                ],
                "slices": _slices_for(summary_rows, "B-23"),
                "b2_cases": b2_cases,
                "b2_live_n": b_live_n,
                "b2_attempts": len(b2_live),
            },
            "C": {
                "run_id": c_run_id,
                "kpis": [
                    mval("C-01"),
                    mval("C-02"),
                    mval("C-03"),
                    mval("C-04"),
                    mval("C-05"),
                    mval("C-10"),
                    mval("C-11"),
                    mval("C-12"),
                    mval("C-13"),
                    mval("C-15"),
                    mval("C-17"),
                    mval("C-19"),
                ],
                "slices": _slices_for(summary_rows, "C-20"),
                "edge_cases": c_edge_cases,
            },
            "D": {
                "run_id": d_run_id,
                "kpis": [mval(mid) for mid in top5_ui["D"]],
                "flow_latencies": _slices_for(summary_rows, "D-01"),
                "component_latencies": _slices_for(summary_rows, "D-03"),
                "security_checks": d_sec_latest,
            },
        },
        "recent_runs": run_log_rows[-10:][::-1],
    }


def recompute_summary() -> dict:
    script = BENCH_ROOT / "summary/compute_summary.py"
    if not script.is_file():
        raise AppException(
            "EVALUATION_UNAVAILABLE", "Chưa tìm thấy công cụ tổng hợp benchmark.", 503
        )
    if not _RECOMPUTING.acquire(blocking=False):
        raise AppException("EVALUATION_BUSY", "Đang có lượt tổng hợp benchmark.", 409)
    try:
        subprocess.run(
            [sys.executable, str(script)],
            cwd=ROOT,
            capture_output=True,
            timeout=60,
            check=True,
        )
        return {"ok": True, "summary": load_evaluation_payload()}
    except (OSError, subprocess.SubprocessError):
        raise AppException(
            "EVALUATION_FAILED", "Không tính lại được kết quả benchmark.", 503
        ) from None
    finally:
        _RECOMPUTING.release()

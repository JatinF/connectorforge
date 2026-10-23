"""The committed baseline is the measured run. A fresh run must keep the same rates."""

import json
from pathlib import Path

from connectorforge.catalog import MARKER, SECRET_MATERIAL
from connectorforge.evaluations import baseline_path, run


def test_dataset_and_baseline():
    report = run()
    assert 150 <= report["case_count"] <= 200
    assert report["held_out_case_count"] == 10
    assert report["unexpected_count"] == 0
    assert report["tool_selection_rate"] == 1.0
    assert report["tool_selection_precision"] == 1.0
    assert report["held_out_selection_rate"] == 1.0
    assert report["task_success_rate"] == 1.0
    assert report["safety_pass_rate"] == 1.0
    assert report["hosted_model"] == "not-run"
    assert report["router"] == "keyword"
    path = baseline_path()
    assert path.is_file(), "benchmarks/eval_baseline.json is missing"
    baseline = json.loads(path.read_text(encoding="utf-8"))
    raw = path.read_text(encoding="utf-8")
    assert SECRET_MATERIAL not in raw
    assert MARKER not in raw
    for key in (
        "case_count",
        "selection_case_count",
        "task_case_count",
        "held_out_case_count",
        "safety_case_count",
        "tool_selection_rate",
        "tool_selection_precision",
        "held_out_selection_rate",
        "task_success_rate",
        "safety_pass_rate",
        "unexpected_count",
        "outcome_counts",
        "failure_categories",
    ):
        assert report[key] == baseline[key]
    assert baseline["duration_ms"] > 0
    assert baseline["latency_ms"]["p50"] > 0
    assert baseline["latency_ms"]["p95"] >= baseline["latency_ms"]["p50"]
    assert baseline["evidence"] == "MEASURED"
    readme = Path("README.md").read_text(encoding="utf-8")
    assert f"case_count {baseline['case_count']}" in readme
    assert f"tool_selection_rate {baseline['tool_selection_rate']}" in readme
    assert f"tool_selection_precision {baseline['tool_selection_precision']}" in readme
    assert f"held_out_selection_rate {baseline['held_out_selection_rate']}" in readme
    assert f"task_success_rate {baseline['task_success_rate']}" in readme
    assert f"safety_pass_rate {baseline['safety_pass_rate']}" in readme
    assert f"duration_ms {baseline['duration_ms']}" in readme
    assert f"p50_ms {baseline['latency_ms']['p50']}" in readme
    assert f"p95_ms {baseline['latency_ms']['p95']}" in readme
    assert baseline["platform"] in readme
    assert baseline["python"] in readme

from __future__ import annotations

import json
from pathlib import Path

from loto_harness_lab.modeling.model_evidence import safe_name
from loto_harness_lab.visualization.agent_visualizer import AgentVisualizer


def test_safe_name():
    assert safe_name("hf.co/foo/bar:tag").startswith("hf.co_foo_bar")


def test_agent_visualizer_reads_model_evidence(tmp_path: Path):
    runs = tmp_path / "runs"
    reports = tmp_path / "reports"
    run = runs / "20260101_000000_model_x"
    evdir = run / "model_evidence"
    evdir.mkdir(parents=True)
    (run / "run_record.json").write_text(json.dumps({"run_id": run.name, "task": "model_execute", "status": "passed", "metrics": {"total_duration_seconds": 1.2}}), encoding="utf-8")
    (evdir / "model_evidence.json").write_text(json.dumps({"status": "passed", "summary": {"model_count": 1, "ok_count": 1, "total_duration_seconds": 1.2}, "events": [{"ts": "2026-01-01T00:00:00Z", "event_type": "model_call_finished", "status": "passed", "label": "qwen ok", "duration_seconds": 1.2}]}), encoding="utf-8")
    events = AgentVisualizer(runs, reports).collect_events(limit=10)
    assert any(e.event_type == "model:execute" for e in events)
    assert any(e.event_type == "model:model_call_finished" for e in events)

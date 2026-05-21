from __future__ import annotations

import json
from pathlib import Path

from loto_harness_lab.visualization.agent_visualizer import AgentVisualizer


def test_agent_visualizer_generates_mmd_and_graphs(tmp_path: Path) -> None:
    runs = tmp_path / "runs"
    reports = tmp_path / "reports"
    run = runs / "20260101_000000_browser_abc"
    run.mkdir(parents=True)
    (run / "run_record.json").write_text(json.dumps({
        "task": "browser_record",
        "status": "passed",
        "metrics": {"browser_duration_seconds": 1.25},
    }), encoding="utf-8")
    (run / "browser_recording.json").write_text(json.dumps({
        "actions": [
            {"action": "goto", "ok": True, "duration_seconds": 0.5, "details": {"name": "open"}},
            {"action": "screenshot", "ok": True, "duration_seconds": 0.1, "details": {"name": "full_page", "full_page": True}},
        ]
    }), encoding="utf-8")

    result = AgentVisualizer(runs, reports).generate(limit=10, compile_mmd=False)

    assert result["summary"]["event_count"] >= 3
    assert Path(result["files"]["agent_flow_mmd"]).exists()
    assert Path(result["files"]["agent_sequence_mmd"]).exists()
    assert Path(result["files"]["timeline_html"]).exists()
    assert "flowchart TD" in Path(result["files"]["agent_flow_mmd"]).read_text(encoding="utf-8")

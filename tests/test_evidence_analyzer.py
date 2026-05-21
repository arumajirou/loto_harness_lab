from __future__ import annotations

import json
from pathlib import Path

from loto_harness_lab.analytics.evidence_analyzer import EvidenceAnalyzer


def test_evidence_analyzer_generates_files(tmp_path: Path) -> None:
    runs = tmp_path / "runs"
    reports = tmp_path / "reports"
    run = runs / "20260101_000000_model_test"
    ev = run / "model_evidence"
    ev.mkdir(parents=True)
    (run / "run_record.json").write_text(json.dumps({"task": "model_execute", "status": "passed", "started_at": "2026-01-01T00:00:00Z"}), encoding="utf-8")
    (ev / "prompt.md").write_text("prompt", encoding="utf-8")
    (ev / "response_qwen.md").write_text("response text", encoding="utf-8")
    (ev / "model_work_flow.mmd").write_text("flowchart TD\nA-->B\n", encoding="utf-8")
    (ev / "model_duration_graph.html").write_text("<html></html>", encoding="utf-8")
    (ev / "model_evidence.json").write_text(json.dumps({
        "task": "model_execute",
        "status": "passed",
        "summary": {"model_count": 1, "ok_count": 1, "failed_count": 0, "total_duration_seconds": 1.2},
        "results": [{"model": "qwen", "ok": True, "duration_seconds": 1.2, "response_path": str(ev / "response_qwen.md")}],
        "events": [{"event_type": "run_completed", "status": "passed"}],
    }), encoding="utf-8")

    result = EvidenceAnalyzer(runs, reports).generate(limit=10)
    assert result["summary"]["run_count"] == 1
    assert result["summary"]["model_output_count"] == 1
    assert (reports / "evidence_cockpit" / "evidence_matrix.csv").exists()
    assert (reports / "evidence_cockpit" / "evidence_sankey.html").exists()
    assert result["summary"]["mean_evidence_score"] is not None

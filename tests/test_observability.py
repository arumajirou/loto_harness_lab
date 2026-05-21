from __future__ import annotations

import json
from pathlib import Path

from loto_harness_lab.observability.metrics_collector import MetricsCollector
from loto_harness_lab.observability.realtime_monitor import RealtimeMonitor
from loto_harness_lab.observability.run_artifact_store import RunArtifactStore
from loto_harness_lab.observability.run_index import RunIndex


def test_run_index_and_metrics_collection(tmp_path: Path) -> None:
    runs = tmp_path / "runs"
    reports = tmp_path / "reports"
    store = RunArtifactStore(runs)
    run = store.create_run("run_checks:smoke", "/target", "/lab", "checks")
    store.write_json(run.run_id, "check_results.json", {"grade": {"pass_rate": 1.0, "passed": True}, "results": []})

    rows = RunIndex(runs).build_rows()
    assert rows[0]["run_id"] == run.run_id
    assert rows[0]["pass_rate"] == 1.0

    result = MetricsCollector(runs, reports).collect()
    assert result.run_count == 1
    assert Path(result.files["run_index_csv"]).exists()
    assert Path(result.files["metrics_csv"]).exists()


def test_realtime_monitor_snapshot(tmp_path: Path) -> None:
    runs = tmp_path / "runs"
    reports = tmp_path / "reports"
    target = tmp_path / "target"
    target.mkdir()
    (target / "a.py").write_text("print('x')", encoding="utf-8")
    mon = RealtimeMonitor(tmp_path, target, runs, reports, "http://127.0.0.1:9/v1")
    snap = mon.snapshot(check_ollama=False, scan_target=True)
    assert snap.target_py_files == 1
    files = mon.write_snapshot(snap)
    assert Path(files["latest"]).exists()
    assert Path(files["jsonl"]).exists()

from __future__ import annotations

import json
from pathlib import Path
from types import SimpleNamespace

from loto_harness_lab.analysis.trace_analyzer import analyze_traces
from loto_harness_lab.analytics.evidence_analyzer import EvidenceAnalyzer
from loto_harness_lab.packaging.upload_packager import UploadPackager


def make_paths(tmp_path: Path) -> SimpleNamespace:
    lab = tmp_path / "lab"
    return SimpleNamespace(
        lab_dir=lab,
        runs_dir=lab / "runs",
        reports_dir=lab / "reports",
        logs_dir=lab / "logs",
        target_project=tmp_path / "target",
    )


def write_json(path: Path, data: dict) -> None:
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(data, ensure_ascii=False), encoding="utf-8")


def test_pack_upload_excludes_failed_browser_run(tmp_path: Path) -> None:
    paths = make_paths(tmp_path)
    failed = paths.runs_dir / "failed_browser"
    ok = paths.runs_dir / "ok_model"
    write_json(failed / "run_record.json", {"run_id": "failed_browser", "task": "app_screen_capture", "status": "failed"})
    write_json(failed / "app_screen_capture.json", {"ok": False, "actions": [{"error": "Internal Server Error"}]})
    write_json(ok / "run_record.json", {"run_id": "ok_model", "task": "model_execute", "status": "passed"})
    write_json(ok / "model_evidence" / "model_evidence.json", {"status": "passed", "summary": {"model_count": 1}, "results": []})
    paths.reports_dir.mkdir(parents=True)
    paths.target_project.mkdir(parents=True)
    result = UploadPackager(paths).create_package(all_runs=True, all_runs_limit=10, output_dir=tmp_path, exclude_failed_browser=True)
    assert "failed_browser" not in result.run_ids
    assert "ok_model" in result.run_ids
    assert any("excluded failed browser" in s.reason for s in result.skipped_files)


def test_evidence_analyzer_penalizes_internal_server_error(tmp_path: Path) -> None:
    runs = tmp_path / "runs"
    reports = tmp_path / "reports"
    r = runs / "browser_error_run"
    write_json(r / "run_record.json", {"run_id": "browser_error_run", "task": "app_screen_capture", "status": "failed"})
    write_json(r / "app_screen_capture.json", {"ok": False, "actions": [{"error": "Detected page error pattern 'internal server error': Internal Server Error"}]})
    (r / "browser_recordings" / "browser_error_run" / "html").mkdir(parents=True, exist_ok=True)
    (r / "browser_recordings" / "browser_error_run" / "html" / "000.html").write_text("Internal Server Error", encoding="utf-8")
    row = EvidenceAnalyzer(runs, reports).collect_runs()[0]
    assert row.quality_level == "error"
    assert "internal_server_error" in row.error_flags
    assert row.evidence_score < 40


def test_trace_analyzer_includes_model_and_browser_events(tmp_path: Path) -> None:
    logs = tmp_path / "logs"
    runs = tmp_path / "runs"
    logs.mkdir()
    mr = runs / "model_run"
    br = runs / "browser_run"
    write_json(mr / "run_record.json", {"run_id": "model_run", "task": "model_execute", "status": "passed"})
    (mr / "model_evidence").mkdir(parents=True)
    (mr / "model_evidence" / "evidence_events.jsonl").write_text('{"event_type":"model:model_call_finished","run_id":"model_run"}\n', encoding="utf-8")
    write_json(br / "run_record.json", {"run_id": "browser_run", "task": "app_screen_capture", "status": "passed"})
    write_json(br / "app_screen_capture.json", {"ok": True, "url": "http://localhost", "actions": [{"action": "goto", "ok": True}], "screenshots": ["a.png"], "duration_seconds": 1})
    result = analyze_traces(logs, runs)
    assert result["run_event_count"] >= 3
    assert "model:model_call_finished" in result["event_type_counts"]
    assert "browser:capture_completed" in result["event_type_counts"]

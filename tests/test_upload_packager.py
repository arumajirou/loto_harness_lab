from __future__ import annotations

import json
import zipfile
from pathlib import Path

from loto_harness_lab.config_loader import LabPaths
from loto_harness_lab.packaging.upload_packager import UploadPackager


def test_pack_upload_redacts_and_includes_prompt(tmp_path: Path) -> None:
    lab = tmp_path / "loto_harness_lab"
    target = tmp_path / "loto_forecast_project"
    runs = lab / "runs"
    logs = lab / "logs"
    reports = lab / "reports"
    mlruns = lab / "mlruns"
    quarantine = lab / "quarantine"
    for p in [target, runs, logs, reports, mlruns, quarantine, lab / "config", lab / "docs"]:
        p.mkdir(parents=True, exist_ok=True)

    run_id = "20260101_000000_checks_test"
    run_dir = runs / run_id
    run_dir.mkdir()
    (runs / "latest").write_text(run_id, encoding="utf-8")
    (run_dir / "report.md").write_text("password=super-secret\nresult ok", encoding="utf-8")
    (lab / "config" / "lab.yaml").write_text("token: abcdef\n", encoding="utf-8")
    (lab / "docs" / "README.md").write_text("hello", encoding="utf-8")
    (target / "main.py").write_text("print('ok')", encoding="utf-8")

    paths = LabPaths(lab, target, runs, logs, reports, mlruns, quarantine)
    result = UploadPackager(paths).create_package(latest=True, output_dir=tmp_path / "exports")

    assert Path(result.zip_path).exists()
    with zipfile.ZipFile(result.zip_path) as zf:
        names = set(zf.namelist())
        assert "PROMPT_FOR_BROWSER_MODEL.md" in names
        assert f"runs/{run_id}/report.md" in names
        assert "MANIFEST.json" in names
        assert "target_project_manifest.json" in names
        report = zf.read(f"runs/{run_id}/report.md").decode("utf-8")
        assert "super-secret" not in report
        assert "***REDACTED***" in report
        manifest = json.loads(zf.read("MANIFEST.json").decode("utf-8"))
        assert manifest["run_ids"] == [run_id]


def test_pack_upload_skips_large_files(tmp_path: Path) -> None:
    lab = tmp_path / "loto_harness_lab"
    target = tmp_path / "loto_forecast_project"
    runs = lab / "runs"
    logs = lab / "logs"
    reports = lab / "reports"
    mlruns = lab / "mlruns"
    quarantine = lab / "quarantine"
    run_id = "run_large"
    for p in [target, runs / run_id, logs, reports, mlruns, quarantine, lab / "config", lab / "docs"]:
        p.mkdir(parents=True, exist_ok=True)
    (runs / "latest").write_text(run_id, encoding="utf-8")
    (runs / run_id / "big.bin").write_bytes(b"0" * 2048)

    paths = LabPaths(lab, target, runs, logs, reports, mlruns, quarantine)
    result = UploadPackager(paths).create_package(latest=True, output_dir=tmp_path / "exports", max_file_mb=0)

    assert any("file too large" in x.reason for x in result.skipped_files)

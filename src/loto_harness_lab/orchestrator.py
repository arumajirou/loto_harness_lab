from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from loto_harness_lab.config_loader import ConfigLoader
from loto_harness_lab.context.repo_manifest import RepoManifest
from loto_harness_lab.evaluation.code_quality_grader import grade_check_results
from loto_harness_lab.evaluation.safety_grader import grade_safety
from loto_harness_lab.observability.jsonl_logger import JsonlLogger
from loto_harness_lab.observability.run_artifact_store import RunArtifactStore
from loto_harness_lab.reports.markdown_reporter import render_run_report
from loto_harness_lab.runners.command_runner import CommandRunner
from loto_harness_lab.runners.db_guard_runner import DbGuardRunner
from loto_harness_lab.runners.test_runner import TestRunner
from loto_harness_lab.safety.policy_engine import PolicyEngine


class LabOrchestrator:
    """診断、棚卸し、安全検査、品質ゲート、レポートを統合する。"""

    def __init__(self, lab_dir: str | Path | None = None):
        self.loader = ConfigLoader(lab_dir)
        self.config = self.loader.load_all()
        self.paths = self.loader.ensure_dirs()
        self.policy = PolicyEngine(self.config.policy.to_dict() if hasattr(self.config.policy, "to_dict") else self.config.policy)
        self.command_runner = CommandRunner(self.policy)
        self.store = RunArtifactStore(self.paths.runs_dir)

    def _logger(self, run_id: str) -> JsonlLogger:
        return JsonlLogger(self.paths.logs_dir / f"{run_id}.jsonl")

    def inventory(self, max_files: int = 20000) -> dict[str, Any]:
        run = self.store.create_run("inventory", str(self.paths.target_project), str(self.paths.lab_dir), "inventory")
        logger = self._logger(run.run_id)
        manifest = RepoManifest(self.paths.target_project).as_dicts(max_files=max_files)
        summary = {
            "target_project": str(self.paths.target_project),
            "file_count": len(manifest),
            "by_suffix": {},
        }
        for item in manifest:
            summary["by_suffix"][item["suffix"] or "<none>"] = summary["by_suffix"].get(item["suffix"] or "<none>", 0) + 1
        self.store.write_json(run.run_id, "manifest.json", {"files": manifest, "summary": summary})
        logger.info(run.run_id, "inventory", "manifest generated", **summary)
        return {"run_id": run.run_id, "summary": summary, "manifest_path": str(self.store.run_dir(run.run_id) / "manifest.json")}

    def scan_safety(self) -> dict[str, Any]:
        run = self.store.create_run("safety_scan", str(self.paths.target_project), str(self.paths.lab_dir), "safety")
        logger = self._logger(run.run_id)
        findings = DbGuardRunner().scan_project(self.paths.target_project)
        grade = grade_safety(findings)
        self.store.write_json(run.run_id, "safety_findings.json", {"findings": findings, "grade": grade})
        logger.info(run.run_id, "safety_scan", "safety scan completed", finding_count=len(findings), grade=grade)
        return {"run_id": run.run_id, "grade": grade, "findings_path": str(self.store.run_dir(run.run_id) / "safety_findings.json")}

    def run_checks(self, profile: str = "smoke") -> dict[str, Any]:
        run = self.store.create_run(f"run_checks:{profile}", str(self.paths.target_project), str(self.paths.lab_dir), "checks")
        logger = self._logger(run.run_id)
        results = TestRunner(self.paths.target_project, self.command_runner).run_profile(profile)
        grade = grade_check_results(results)
        self.store.write_json(run.run_id, "check_results.json", {"profile": profile, "results": results, "grade": grade})
        logger.info(run.run_id, "run_checks", "checks completed", profile=profile, grade=grade)
        report = render_run_report(run.run_id, "Loto Harness Check Report", {"profile": profile, "grade": grade, "results": results})
        self.store.write_text(run.run_id, "report.md", report)
        return {"run_id": run.run_id, "grade": grade, "report_path": str(self.store.run_dir(run.run_id) / "report.md")}

    def latest_report(self) -> str | None:
        run_id = self.store.latest_run_id()
        if not run_id:
            return None
        p = self.store.run_dir(run_id) / "report.md"
        return p.read_text(encoding="utf-8") if p.exists() else None

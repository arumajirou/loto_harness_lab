from __future__ import annotations

import json
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import pandas as pd


def _load_json(path: Path) -> dict[str, Any]:
    try:
        if path.exists():
            return json.loads(path.read_text(encoding="utf-8"))
    except Exception:
        return {}
    return {}


def _sum_command_duration(obj: Any) -> float:
    total = 0.0
    if isinstance(obj, dict):
        if isinstance(obj.get("duration_seconds"), (int, float)):
            total += float(obj["duration_seconds"])
        for value in obj.values():
            total += _sum_command_duration(value)
    elif isinstance(obj, list):
        for value in obj:
            total += _sum_command_duration(value)
    return round(total, 4)


@dataclass
class RunIndexRow:
    run_id: str
    task: str = "unknown"
    created_at: str = ""
    status: str = "unknown"
    primary_metric: str = ""
    primary_value: float | None = None
    pass_rate: float | None = None
    safety_score: float | None = None
    finding_count: int | None = None
    model_count: int | None = None
    mean_rubric_score: float | None = None
    total_duration_seconds: float | None = None
    artifact_count: int = 0
    report_exists: bool = False
    run_dir: str = ""

    def to_dict(self) -> dict[str, Any]:
        return self.__dict__.copy()


class RunIndex:
    """`runs/<run_id>/` を走査し、分析しやすい表に変換する。"""

    def __init__(self, runs_dir: str | Path):
        self.runs_dir = Path(runs_dir)

    def iter_run_dirs(self, limit: int | None = None) -> list[Path]:
        if not self.runs_dir.exists():
            return []
        dirs = [p for p in self.runs_dir.iterdir() if p.is_dir() and p.name != "latest"]
        dirs = sorted(dirs, key=lambda p: p.name, reverse=True)
        return dirs[:limit] if limit else dirs

    def latest_run_id(self) -> str | None:
        latest = self.runs_dir / "latest"
        if latest.exists():
            value = latest.read_text(encoding="utf-8").strip()
            if value:
                return value
        dirs = self.iter_run_dirs(limit=1)
        return dirs[0].name if dirs else None

    def build_rows(self, limit: int | None = None) -> list[dict[str, Any]]:
        return [self._row_from_dir(d).to_dict() for d in self.iter_run_dirs(limit=limit)]

    def to_dataframe(self, limit: int | None = None) -> pd.DataFrame:
        return pd.DataFrame(self.build_rows(limit=limit))

    def write_index(self, output_dir: str | Path, limit: int | None = None) -> dict[str, str]:
        output = Path(output_dir)
        output.mkdir(parents=True, exist_ok=True)
        rows = self.build_rows(limit=limit)
        json_path = output / "run_index.json"
        csv_path = output / "run_index.csv"
        json_path.write_text(json.dumps({"rows": rows}, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        pd.DataFrame(rows).to_csv(csv_path, index=False)
        return {"json": str(json_path), "csv": str(csv_path)}

    def _row_from_dir(self, run_dir: Path) -> RunIndexRow:
        record = _load_json(run_dir / "run_record.json")
        row = RunIndexRow(
            run_id=record.get("run_id") or run_dir.name,
            task=record.get("task") or "unknown",
            created_at=record.get("created_at") or "",
            status=record.get("status") or "created",
            artifact_count=len([p for p in run_dir.rglob("*") if p.is_file()]),
            report_exists=(run_dir / "report.md").exists(),
            run_dir=str(run_dir),
        )

        check = _load_json(run_dir / "check_results.json")
        if check:
            grade = check.get("grade", {})
            row.primary_metric = "check_pass_rate"
            row.primary_value = grade.get("pass_rate")
            row.pass_rate = grade.get("pass_rate")
            row.status = "passed" if grade.get("passed") else "failed"
            row.total_duration_seconds = _sum_command_duration(check.get("results", []))

        safety = _load_json(run_dir / "safety_findings.json")
        if safety:
            grade = safety.get("grade", {})
            row.primary_metric = "safety_score"
            row.primary_value = grade.get("safety_score")
            row.safety_score = grade.get("safety_score")
            row.finding_count = grade.get("finding_count")
            row.status = "passed" if grade.get("passed") else "failed"

        ollama = _load_json(run_dir / "ollama_review.json")
        if ollama:
            results = ollama.get("results", []) or []
            scores = [r.get("rubric_score") for r in results if isinstance(r.get("rubric_score"), (int, float))]
            durations = [r.get("duration_seconds") for r in results if isinstance(r.get("duration_seconds"), (int, float))]
            row.primary_metric = "mean_rubric_score"
            row.primary_value = round(sum(scores) / len(scores), 4) if scores else None
            row.mean_rubric_score = row.primary_value
            row.model_count = len(results)
            row.total_duration_seconds = round(sum(float(x) for x in durations), 4) if durations else None
            row.status = "passed" if any(r.get("ok") for r in results) else "failed"


        browser_record = _load_json(run_dir / "browser_recording.json")
        if browser_record:
            row.primary_metric = "browser_screenshot_count"
            row.primary_value = len(browser_record.get("screenshots") or [])
            row.total_duration_seconds = browser_record.get("duration_seconds")
            row.status = "passed" if browser_record.get("ok") else "failed"

        browser_shots = _load_json(run_dir / "browser_screenshots.json")
        if browser_shots:
            results = browser_shots.get("results", []) or []
            ok_count = len([r for r in results if r.get("ok")])
            shot_count = sum(len(r.get("screenshots") or []) for r in results)
            durations = [r.get("duration_seconds") for r in results if isinstance(r.get("duration_seconds"), (int, float))]
            row.primary_metric = "browser_screenshot_count"
            row.primary_value = shot_count
            row.total_duration_seconds = round(sum(float(x) for x in durations), 4) if durations else None
            row.status = "passed" if results and ok_count == len(results) else "failed"

        forecast = _load_json(run_dir / "forecast_metrics.json")
        if forecast:
            metrics = forecast.get("metrics", {})
            # Prefer sMAPE because it is scale-aware enough for quick comparisons.
            for key in ["smape", "sMAPE", "rmse", "RMSE", "mae", "MAE"]:
                if isinstance(metrics.get(key), (int, float)):
                    row.primary_metric = key
                    row.primary_value = float(metrics[key])
                    break
            row.status = "passed" if row.primary_value is not None else "unknown"

        return row

from __future__ import annotations

import json
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import pandas as pd

from .run_index import RunIndex


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class MetricsCollectionResult:
    created_at: str
    run_count: int
    files: dict[str, str]
    summary: dict[str, Any]

    def to_dict(self) -> dict[str, Any]:
        return {
            "created_at": self.created_at,
            "run_count": self.run_count,
            "files": self.files,
            "summary": self.summary,
        }


class MetricsCollector:
    """run成果物から定量メトリクスを抽出し、時系列CSV/JSONへ集約する。"""

    def __init__(self, runs_dir: str | Path, reports_dir: str | Path):
        self.runs_dir = Path(runs_dir)
        self.reports_dir = Path(reports_dir)
        self.reports_dir.mkdir(parents=True, exist_ok=True)

    def collect(self, limit: int | None = None) -> MetricsCollectionResult:
        index = RunIndex(self.runs_dir)
        rows = index.build_rows(limit=limit)
        df = pd.DataFrame(rows)

        run_index_csv = self.reports_dir / "run_index.csv"
        run_index_json = self.reports_dir / "run_index.json"
        metrics_csv = self.reports_dir / "metrics_timeseries.csv"
        metrics_jsonl = self.reports_dir / "metrics_timeseries.jsonl"
        summary_json = self.reports_dir / "observability_summary.json"

        df.to_csv(run_index_csv, index=False)
        run_index_json.write_text(json.dumps({"rows": rows}, ensure_ascii=False, indent=2, default=str), encoding="utf-8")

        metrics_rows = self._to_metric_rows(rows)
        metrics_df = pd.DataFrame(metrics_rows)
        metrics_df.to_csv(metrics_csv, index=False)
        with metrics_jsonl.open("w", encoding="utf-8") as f:
            for row in metrics_rows:
                f.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")

        summary = self._summary(df)
        summary_json.write_text(json.dumps(summary, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        return MetricsCollectionResult(
            created_at=utc_now_iso(),
            run_count=len(rows),
            files={
                "run_index_csv": str(run_index_csv),
                "run_index_json": str(run_index_json),
                "metrics_csv": str(metrics_csv),
                "metrics_jsonl": str(metrics_jsonl),
                "summary_json": str(summary_json),
            },
            summary=summary,
        )

    def _to_metric_rows(self, rows: list[dict[str, Any]]) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        for row in rows:
            base = {
                "timestamp": row.get("created_at") or "",
                "run_id": row.get("run_id"),
                "task": row.get("task"),
                "status": row.get("status"),
            }
            for metric in [
                "primary_value",
                "pass_rate",
                "safety_score",
                "finding_count",
                "mean_rubric_score",
                "total_duration_seconds",
                "artifact_count",
                "model_count",
            ]:
                value = row.get(metric)
                if value is not None and value != "":
                    out.append({**base, "metric": metric, "value": value})
        return out

    def _summary(self, df: pd.DataFrame) -> dict[str, Any]:
        if df.empty:
            return {
                "run_count": 0,
                "status_counts": {},
                "task_counts": {},
                "latest_run_id": None,
                "failure_rate": None,
                "mean_pass_rate": None,
                "mean_rubric_score": None,
                "mean_duration_seconds": None,
                "safety_finding_total": 0,
            }
        status_counts = df.get("status", pd.Series(dtype=str)).fillna("unknown").value_counts().to_dict()
        task_counts = df.get("task", pd.Series(dtype=str)).fillna("unknown").value_counts().to_dict()
        failed = int(status_counts.get("failed", 0))
        run_count = int(len(df))
        return {
            "run_count": run_count,
            "status_counts": status_counts,
            "task_counts": task_counts,
            "latest_run_id": df.iloc[0].get("run_id") if len(df) else None,
            "failure_rate": round(failed / run_count, 4) if run_count else None,
            "mean_pass_rate": self._mean(df, "pass_rate"),
            "mean_rubric_score": self._mean(df, "mean_rubric_score"),
            "mean_duration_seconds": self._mean(df, "total_duration_seconds"),
            "safety_finding_total": int(pd.to_numeric(df.get("finding_count"), errors="coerce").fillna(0).sum()) if "finding_count" in df else 0,
        }

    @staticmethod
    def _mean(df: pd.DataFrame, col: str) -> float | None:
        if col not in df:
            return None
        series = pd.to_numeric(df[col], errors="coerce").dropna()
        if series.empty:
            return None
        return round(float(series.mean()), 4)

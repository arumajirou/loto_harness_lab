from __future__ import annotations

from contextlib import contextmanager
from pathlib import Path
from typing import Any, Iterator


class MLflowTracker:
    """MLflowが導入済みなら記録し、未導入なら何もしない安全なラッパー。"""

    def __init__(self, tracking_uri: str | None = None, experiment_name: str = "loto_harness_lab"):
        self.enabled = False
        self.mlflow = None
        try:
            import mlflow  # type: ignore
            self.mlflow = mlflow
            if tracking_uri:
                mlflow.set_tracking_uri(tracking_uri)
            mlflow.set_experiment(experiment_name)
            self.enabled = True
        except Exception:
            self.enabled = False

    @contextmanager
    def start_run(self, run_name: str | None = None) -> Iterator[None]:
        if not self.enabled or self.mlflow is None:
            yield
            return
        with self.mlflow.start_run(run_name=run_name):
            yield

    def log_params(self, params: dict[str, Any]) -> None:
        if self.enabled and self.mlflow is not None:
            self.mlflow.log_params({k: str(v)[:250] for k, v in params.items()})

    def log_metrics(self, metrics: dict[str, float]) -> None:
        if self.enabled and self.mlflow is not None:
            self.mlflow.log_metrics(metrics)

    def log_artifact(self, path: str | Path) -> None:
        if self.enabled and self.mlflow is not None:
            self.mlflow.log_artifact(str(path))

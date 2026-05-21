from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pandas as pd


class MetricsStore:
    """メトリクスをJSONL/CSVで保存・読み込みする。"""

    def __init__(self, reports_dir: str | Path):
        self.reports_dir = Path(reports_dir)
        self.reports_dir.mkdir(parents=True, exist_ok=True)
        self.metrics_jsonl = self.reports_dir / "metrics.jsonl"

    def append(self, row: dict[str, Any]) -> None:
        with self.metrics_jsonl.open("a", encoding="utf-8") as f:
            f.write(json.dumps(row, ensure_ascii=False, default=str) + "\n")

    def to_dataframe(self) -> pd.DataFrame:
        if not self.metrics_jsonl.exists():
            return pd.DataFrame()
        rows = [json.loads(line) for line in self.metrics_jsonl.read_text(encoding="utf-8").splitlines() if line.strip()]
        return pd.DataFrame(rows)

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

from .trace_schema import RunRecord, new_run_id


class RunArtifactStore:
    """runごとの成果物を `runs/<run_id>/` に保存する。"""

    def __init__(self, runs_dir: str | Path):
        self.runs_dir = Path(runs_dir)
        self.runs_dir.mkdir(parents=True, exist_ok=True)

    def create_run(self, task: str, target_project: str, lab_dir: str, prefix: str = "lab") -> RunRecord:
        record = RunRecord(
            run_id=new_run_id(prefix),
            task=task,
            target_project=target_project,
            lab_dir=lab_dir,
        )
        run_dir = self.run_dir(record.run_id)
        run_dir.mkdir(parents=True, exist_ok=True)
        self.write_json(record.run_id, "run_record.json", record.to_dict())
        (self.runs_dir / "latest").write_text(record.run_id, encoding="utf-8")
        return record

    def run_dir(self, run_id: str) -> Path:
        return self.runs_dir / run_id

    def latest_run_id(self) -> str | None:
        p = self.runs_dir / "latest"
        return p.read_text(encoding="utf-8").strip() if p.exists() else None

    def write_text(self, run_id: str, rel: str, content: str) -> Path:
        path = self.run_dir(run_id) / rel
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(content, encoding="utf-8")
        return path

    def write_json(self, run_id: str, rel: str, data: dict[str, Any]) -> Path:
        return self.write_text(run_id, rel, json.dumps(data, ensure_ascii=False, indent=2, default=str))


    def update_run(self, run_id: str, **updates: Any) -> Path:
        """run_record.json を部分更新する。"""
        path = self.run_dir(run_id) / "run_record.json"
        data = self.read_json(run_id, "run_record.json") if path.exists() else {"run_id": run_id}
        for key, value in updates.items():
            if key == "metrics" and isinstance(value, dict):
                base = data.get("metrics") if isinstance(data.get("metrics"), dict) else {}
                base.update(value)
                data["metrics"] = base
            elif key == "artifacts" and isinstance(value, list):
                base = data.get("artifacts") if isinstance(data.get("artifacts"), list) else []
                data["artifacts"] = [*base, *value]
            else:
                data[key] = value
        return self.write_json(run_id, "run_record.json", data)

    def read_json(self, run_id: str, rel: str) -> dict[str, Any]:
        return json.loads((self.run_dir(run_id) / rel).read_text(encoding="utf-8"))

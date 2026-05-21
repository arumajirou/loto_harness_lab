from __future__ import annotations

import json
from pathlib import Path
from threading import Lock
from typing import Any

from .trace_schema import TraceEvent


class JsonlLogger:
    """JSON Lines形式でイベントを追記保存するロガー。"""

    def __init__(self, path: str | Path):
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._lock = Lock()

    def write(self, event: TraceEvent | dict[str, Any]) -> None:
        payload = event.to_dict() if isinstance(event, TraceEvent) else event
        with self._lock:
            with self.path.open("a", encoding="utf-8") as f:
                f.write(json.dumps(payload, ensure_ascii=False, default=str) + "\n")

    def info(self, run_id: str, event_type: str, message: str, **data: Any) -> None:
        self.write(TraceEvent(run_id=run_id, event_type=event_type, message=message, data=data))

    def error(self, run_id: str, event_type: str, message: str, **data: Any) -> None:
        self.write(TraceEvent(run_id=run_id, event_type=event_type, level="ERROR", message=message, data=data))

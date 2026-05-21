from __future__ import annotations

import hashlib
import os
import socket
import uuid
from dataclasses import asdict, dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any, Literal


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


def short_hash(text: str, length: int = 10) -> str:
    return hashlib.sha256(text.encode("utf-8", errors="ignore")).hexdigest()[:length]


def new_run_id(prefix: str = "run") -> str:
    ts = datetime.now().strftime("%Y%m%d_%H%M%S")
    return f"{ts}_{prefix}_{uuid.uuid4().hex[:8]}"


@dataclass
class TraceEvent:
    event_type: str
    run_id: str
    trace_id: str = field(default_factory=lambda: uuid.uuid4().hex)
    timestamp: str = field(default_factory=utc_now_iso)
    level: Literal["DEBUG", "INFO", "WARNING", "ERROR"] = "INFO"
    message: str = ""
    component: str = "loto_harness_lab"
    data: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class CommandResult:
    command: list[str]
    cwd: str
    returncode: int
    started_at: str
    ended_at: str
    duration_seconds: float
    stdout: str
    stderr: str
    blocked: bool = False
    risk_level: str = "low"
    reason: str = ""

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


@dataclass
class RunRecord:
    run_id: str
    task: str
    target_project: str
    lab_dir: str
    created_at: str = field(default_factory=utc_now_iso)
    hostname: str = field(default_factory=socket.gethostname)
    pid: int = field(default_factory=os.getpid)
    status: str = "created"
    metrics: dict[str, Any] = field(default_factory=dict)
    artifacts: list[str] = field(default_factory=list)

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)

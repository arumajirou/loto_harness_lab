from __future__ import annotations

import json
import shutil
import subprocess
import time
from dataclasses import dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import psutil
import requests

from .run_index import RunIndex


def utc_now_iso() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass
class MonitorSnapshot:
    timestamp: str
    cpu_percent: float
    memory_percent: float
    memory_available_gb: float
    disk_percent: float
    disk_free_gb: float
    process_counts: dict[str, int]
    latest_run_id: str | None
    run_count: int
    target_py_files: int
    target_total_files: int
    ollama_api_ok: bool | None
    ollama_model_count: int | None
    nvidia_gpu: list[dict[str, Any]]

    def to_dict(self) -> dict[str, Any]:
        return self.__dict__.copy()


class RealtimeMonitor:
    """CPU/メモリ/ディスク/主要プロセス/Ollama/GPU/run数を周期取得する。"""

    def __init__(
        self,
        lab_dir: str | Path,
        target_project: str | Path,
        runs_dir: str | Path,
        reports_dir: str | Path,
        ollama_base_url: str = "http://localhost:11434/v1",
    ):
        self.lab_dir = Path(lab_dir)
        self.target_project = Path(target_project)
        self.runs_dir = Path(runs_dir)
        self.reports_dir = Path(reports_dir)
        self.ollama_base_url = ollama_base_url.rstrip("/")
        self.reports_dir.mkdir(parents=True, exist_ok=True)

    def snapshot(self, check_ollama: bool = True, scan_target: bool = False) -> MonitorSnapshot:
        mem = psutil.virtual_memory()
        disk = psutil.disk_usage(str(self.lab_dir if self.lab_dir.exists() else Path.cwd()))
        counts = self._process_counts()
        idx = RunIndex(self.runs_dir)
        run_dirs = idx.iter_run_dirs()
        py_files, total_files = self._target_counts(scan_target=scan_target)
        ok, model_count = self._ollama_status() if check_ollama else (None, None)
        return MonitorSnapshot(
            timestamp=utc_now_iso(),
            cpu_percent=float(psutil.cpu_percent(interval=0.1)),
            memory_percent=float(mem.percent),
            memory_available_gb=round(mem.available / (1024**3), 4),
            disk_percent=float(disk.percent),
            disk_free_gb=round(disk.free / (1024**3), 4),
            process_counts=counts,
            latest_run_id=idx.latest_run_id(),
            run_count=len(run_dirs),
            target_py_files=py_files,
            target_total_files=total_files,
            ollama_api_ok=ok,
            ollama_model_count=model_count,
            nvidia_gpu=self._nvidia_snapshot(),
        )

    def write_snapshot(self, snapshot: MonitorSnapshot) -> dict[str, str]:
        latest = self.reports_dir / "latest_monitor_snapshot.json"
        jsonl = self.reports_dir / "realtime_metrics.jsonl"
        payload = snapshot.to_dict()
        latest.write_text(json.dumps(payload, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        with jsonl.open("a", encoding="utf-8") as f:
            f.write(json.dumps(payload, ensure_ascii=False, default=str) + "\n")
        return {"latest": str(latest), "jsonl": str(jsonl)}

    def run_loop(self, interval_seconds: float = 5.0, samples: int = 12, check_ollama: bool = True) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        for i in range(max(1, samples)):
            snap = self.snapshot(check_ollama=check_ollama, scan_target=(i == 0))
            self.write_snapshot(snap)
            rows.append(snap.to_dict())
            if i < samples - 1:
                time.sleep(max(0.2, interval_seconds))
        return rows

    def _process_counts(self) -> dict[str, int]:
        names = {"python": 0, "streamlit": 0, "ollama": 0, "codex": 0, "pytest": 0}
        for proc in psutil.process_iter(["name", "cmdline"]):
            try:
                name = (proc.info.get("name") or "").lower()
                cmd = " ".join(proc.info.get("cmdline") or []).lower()
                text = f"{name} {cmd}"
                for key in names:
                    if key in text:
                        names[key] += 1
            except (psutil.NoSuchProcess, psutil.AccessDenied):
                continue
        return names

    def _target_counts(self, scan_target: bool) -> tuple[int, int]:
        if not scan_target or not self.target_project.exists():
            return (0, 0)
        total = 0
        py = 0
        ignored = {".git", ".venv", "node_modules", "__pycache__", ".mypy_cache", ".pytest_cache"}
        for p in self.target_project.rglob("*"):
            if any(part in ignored for part in p.parts):
                continue
            if p.is_file():
                total += 1
                if p.suffix == ".py":
                    py += 1
        return py, total

    def _ollama_status(self) -> tuple[bool, int | None]:
        try:
            # /api/tags is stable for Ollama even when using OpenAI-compatible /v1 for chat.
            url = self.ollama_base_url.replace("/v1", "") + "/api/tags"
            res = requests.get(url, timeout=2)
            if res.ok:
                data = res.json()
                return True, len(data.get("models", []))
        except Exception:
            return False, None
        return False, None

    def _nvidia_snapshot(self) -> list[dict[str, Any]]:
        if shutil.which("nvidia-smi") is None:
            return []
        cmd = [
            "nvidia-smi",
            "--query-gpu=index,name,utilization.gpu,memory.used,memory.total,temperature.gpu,power.draw",
            "--format=csv,noheader,nounits",
        ]
        try:
            proc = subprocess.run(cmd, capture_output=True, text=True, timeout=3)
        except Exception:
            return []
        if proc.returncode != 0:
            return []
        rows: list[dict[str, Any]] = []
        for line in proc.stdout.splitlines():
            parts = [p.strip() for p in line.split(",")]
            if len(parts) >= 7:
                rows.append({
                    "index": parts[0],
                    "name": parts[1],
                    "gpu_util_percent": _float(parts[2]),
                    "memory_used_mb": _float(parts[3]),
                    "memory_total_mb": _float(parts[4]),
                    "temperature_c": _float(parts[5]),
                    "power_draw_w": _float(parts[6]),
                })
        return rows


def _float(value: str) -> float | None:
    try:
        return float(value)
    except Exception:
        return None

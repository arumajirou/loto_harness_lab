from __future__ import annotations

import json
from collections import Counter
from pathlib import Path
from typing import Any

import pandas as pd


def load_trace_events(logs_dir: str | Path, limit_files: int | None = None) -> list[dict[str, Any]]:
    logs = Path(logs_dir)
    if not logs.exists():
        return []
    files = sorted(logs.glob("*.jsonl"), key=lambda p: p.name, reverse=True)
    if limit_files:
        files = files[:limit_files]
    rows: list[dict[str, Any]] = []
    for path in files:
        for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
            if not line.strip():
                continue
            try:
                row = json.loads(line)
                row["log_file"] = path.name
                row.setdefault("event_source", "logs")
                rows.append(row)
            except Exception:
                rows.append({"level": "ERROR", "event_type": "parse_error", "message": line[:500], "log_file": path.name, "event_source": "logs"})
    return rows


def load_run_events(runs_dir: str | Path | None, limit_runs: int = 200) -> list[dict[str, Any]]:
    if not runs_dir:
        return []
    root = Path(runs_dir)
    if not root.exists():
        return []
    events: list[dict[str, Any]] = []
    run_dirs = sorted([p for p in root.iterdir() if p.is_dir()], key=lambda p: p.name, reverse=True)[:limit_runs]
    for run_dir in run_dirs:
        run_id = run_dir.name
        record = _read_json(run_dir / "run_record.json")
        if record:
            events.append({
                "event_source": "run_record",
                "event_type": f"run:{record.get('task', 'unknown')}",
                "run_id": run_id,
                "level": "ERROR" if record.get("status") == "failed" else "INFO",
                "status": record.get("status"),
                "task": record.get("task"),
                "timestamp": record.get("started_at"),
                "duration_seconds": _metric_duration(record),
            })
        ev_jsonl = run_dir / "model_evidence" / "evidence_events.jsonl"
        if ev_jsonl.exists():
            for line in ev_jsonl.read_text(encoding="utf-8", errors="ignore").splitlines():
                if not line.strip():
                    continue
                try:
                    ev = json.loads(line)
                except Exception:
                    ev = {"message": line[:500], "event_type": "model:parse_error", "level": "ERROR"}
                ev.setdefault("run_id", run_id)
                ev.setdefault("level", "INFO")
                ev.setdefault("event_source", "model_evidence")
                events.append(ev)
        app_capture = _read_json(run_dir / "app_screen_capture.json")
        if app_capture:
            ok = bool(app_capture.get("ok"))
            events.append({
                "event_source": "browser_capture",
                "event_type": "browser:capture_completed",
                "run_id": run_id,
                "level": "INFO" if ok else "ERROR",
                "status": "passed" if ok else "failed",
                "url": app_capture.get("url"),
                "duration_seconds": app_capture.get("duration_seconds"),
                "screenshot_count": len(app_capture.get("screenshots") or []),
                "trace_zip_path": app_capture.get("trace_zip_path"),
                "timestamp": app_capture.get("ended_at") or app_capture.get("started_at"),
            })
            for action in app_capture.get("actions") or []:
                if not isinstance(action, dict):
                    continue
                events.append({
                    "event_source": "browser_capture",
                    "event_type": f"browser:{action.get('action', 'action')}",
                    "run_id": run_id,
                    "level": "INFO" if action.get("ok") else "ERROR",
                    "status": "passed" if action.get("ok") else "failed",
                    "duration_seconds": action.get("duration_seconds"),
                    "timestamp": action.get("ended_at") or action.get("started_at"),
                    "error": action.get("error"),
                    "screenshot_path": action.get("screenshot_path"),
                    "html_path": action.get("html_path"),
                })
    return events


def analyze_traces(logs_dir: str | Path, runs_dir: str | Path | None = None) -> dict[str, Any]:
    log_events = load_trace_events(logs_dir)
    run_events = load_run_events(runs_dir)
    events = [*log_events, *run_events]
    levels = Counter(str(e.get("level", "INFO")) for e in events)
    event_types = Counter(str(e.get("event_type", "unknown")) for e in events)
    event_sources = Counter(str(e.get("event_source", "unknown")) for e in events)
    run_ids = Counter(str(e.get("run_id", "")) for e in events if e.get("run_id"))
    slow_commands = _slow_commands(runs_dir) if runs_dir else []
    failures = _failed_steps(runs_dir) if runs_dir else []
    failures.extend(_failed_run_events(run_events))
    return {
        "event_count": len(events),
        "log_event_count": len(log_events),
        "run_event_count": len(run_events),
        "level_counts": dict(levels),
        "event_type_counts": dict(event_types),
        "event_source_counts": dict(event_sources),
        "run_event_counts": dict(run_ids.most_common(50)),
        "slow_commands": slow_commands[:50],
        "failed_steps": failures[:100],
    }


def trace_dataframe(logs_dir: str | Path, runs_dir: str | Path | None = None) -> pd.DataFrame:
    return pd.DataFrame([*load_trace_events(logs_dir), *load_run_events(runs_dir)])


def _read_json(path: Path) -> dict[str, Any]:
    try:
        return json.loads(path.read_text(encoding="utf-8", errors="ignore"))
    except Exception:
        return {}


def _metric_duration(record: dict[str, Any]) -> Any:
    metrics = record.get("metrics") if isinstance(record.get("metrics"), dict) else {}
    for key in ["duration_seconds", "total_duration_seconds", "browser_duration_seconds"]:
        if key in metrics:
            return metrics.get(key)
    return record.get("duration_seconds")


def _failed_run_events(events: list[dict[str, Any]]) -> list[dict[str, Any]]:
    out: list[dict[str, Any]] = []
    for e in events:
        if str(e.get("level")) == "ERROR" or str(e.get("status")) == "failed":
            out.append({
                "run_id": e.get("run_id"),
                "step": e.get("event_type"),
                "returncode": None,
                "stderr_tail": str(e.get("error") or e.get("message") or "")[-1000:],
            })
    return out


def _slow_commands(runs_dir: str | Path | None) -> list[dict[str, Any]]:
    if not runs_dir:
        return []
    root = Path(runs_dir)
    rows: list[dict[str, Any]] = []
    for check_file in root.glob("*/check_results.json"):
        try:
            data = json.loads(check_file.read_text(encoding="utf-8"))
        except Exception:
            continue
        for item in data.get("results", []):
            result = item.get("result", {}) if isinstance(item, dict) else {}
            duration = result.get("duration_seconds")
            if isinstance(duration, (int, float)):
                rows.append({
                    "run_id": check_file.parent.name,
                    "step": item.get("step"),
                    "duration_seconds": duration,
                    "returncode": result.get("returncode"),
                    "command": " ".join(result.get("command", [])),
                })
    return sorted(rows, key=lambda r: r.get("duration_seconds") or 0, reverse=True)


def _failed_steps(runs_dir: str | Path | None) -> list[dict[str, Any]]:
    if not runs_dir:
        return []
    root = Path(runs_dir)
    rows: list[dict[str, Any]] = []
    for check_file in root.glob("*/check_results.json"):
        try:
            data = json.loads(check_file.read_text(encoding="utf-8"))
        except Exception:
            continue
        for item in data.get("results", []):
            if isinstance(item, dict) and item.get("status") == "failed":
                result = item.get("result", {})
                rows.append({
                    "run_id": check_file.parent.name,
                    "step": item.get("step"),
                    "returncode": result.get("returncode"),
                    "stderr_tail": str(result.get("stderr", ""))[-1000:],
                })
    return rows

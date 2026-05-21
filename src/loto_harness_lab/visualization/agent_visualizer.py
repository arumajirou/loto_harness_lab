from __future__ import annotations

import csv
import json
import shutil
import subprocess
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import plotly.graph_objects as go


def _utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def _safe_text(value: object, limit: int = 80) -> str:
    text = str(value or "").replace("\n", " ").replace("\r", " ").strip()
    for ch in ['"', "'", "`", "|", "[", "]", "{", "}"]:
        text = text.replace(ch, " ")
    return (text or "unknown")[:limit]


def _read_json(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


@dataclass
class AgentEvent:
    run_id: str
    event_type: str
    status: str
    label: str
    started_at: str | None = None
    ended_at: str | None = None
    duration_seconds: float | None = None
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "event_type": self.event_type,
            "status": self.status,
            "label": self.label,
            "started_at": self.started_at,
            "ended_at": self.ended_at,
            "duration_seconds": self.duration_seconds,
            "details": self.details,
        }


class AgentVisualizer:
    """runs/reportsを読み取り、エージェント挙動のMMD/HTMLグラフを生成する。"""

    def __init__(self, runs_dir: str | Path, reports_dir: str | Path):
        self.runs_dir = Path(runs_dir)
        self.reports_dir = Path(reports_dir)
        self.output_dir = self.reports_dir / "visualizations"
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def collect_events(self, limit: int = 50) -> list[AgentEvent]:
        run_dirs = [p for p in self.runs_dir.iterdir() if p.is_dir()] if self.runs_dir.exists() else []
        run_dirs = sorted(run_dirs, key=lambda p: p.name, reverse=True)[:limit]
        events: list[AgentEvent] = []
        for run_dir in reversed(run_dirs):
            run_id = run_dir.name
            record = _read_json(run_dir / "run_record.json")
            task = str(record.get("task") or record.get("event_type") or "run")
            status = str(record.get("status") or "created")
            metrics = record.get("metrics") if isinstance(record.get("metrics"), dict) else {}
            duration = metrics.get("browser_duration_seconds") or metrics.get("total_duration_seconds")
            events.append(
                AgentEvent(
                    run_id=run_id,
                    event_type=task,
                    status=status,
                    label=f"{task}:{status}",
                    started_at=record.get("started_at"),
                    ended_at=record.get("ended_at"),
                    duration_seconds=float(duration) if duration is not None else None,
                    details={"metrics": metrics},
                )
            )
            browser_json = _read_json(run_dir / "browser_recording.json")
            if browser_json:
                for action in browser_json.get("actions", []) or []:
                    if not isinstance(action, dict):
                        continue
                    events.append(
                        AgentEvent(
                            run_id=run_id,
                            event_type=f"browser:{action.get('action', 'action')}",
                            status="passed" if action.get("ok") else "failed",
                            label=str(action.get("details", {}).get("name") or action.get("action") or "browser_action"),
                            started_at=action.get("started_at"),
                            ended_at=action.get("ended_at"),
                            duration_seconds=float(action.get("duration_seconds") or 0),
                            details={
                                "screenshot_path": action.get("screenshot_path"),
                                "html_path": action.get("html_path"),
                                "error": action.get("error"),
                            },
                        )
                    )
            screenshots_json = _read_json(run_dir / "browser_screenshots.json")
            if screenshots_json:
                for result in screenshots_json.get("results", []) or []:
                    if not isinstance(result, dict):
                        continue
                    events.append(
                        AgentEvent(
                            run_id=run_id,
                            event_type="browser:screenshot_session",
                            status="passed" if result.get("ok") else "failed",
                            label=f"screenshots={len(result.get('screenshots') or [])}",
                            started_at=result.get("started_at"),
                            ended_at=result.get("ended_at"),
                            duration_seconds=float(result.get("duration_seconds") or 0),
                            details={"url": result.get("url"), "trace_zip_path": result.get("trace_zip_path")},
                        )
                    )
            model_evidence = _read_json(run_dir / "model_evidence" / "model_evidence.json")
            if model_evidence:
                summary = model_evidence.get("summary") if isinstance(model_evidence.get("summary"), dict) else {}
                events.append(
                    AgentEvent(
                        run_id=run_id,
                        event_type="model:execute",
                        status=str(model_evidence.get("status") or record.get("status") or "created"),
                        label=f"models={summary.get('model_count', 0)} ok={summary.get('ok_count', 0)}",
                        started_at=record.get("started_at"),
                        ended_at=record.get("ended_at"),
                        duration_seconds=float(summary.get("total_duration_seconds") or 0),
                        details={"summary": summary},
                    )
                )
                for item in model_evidence.get("events", []) or []:
                    if not isinstance(item, dict):
                        continue
                    events.append(
                        AgentEvent(
                            run_id=run_id,
                            event_type=f"model:{item.get('event_type', 'event')}",
                            status=str(item.get("status") or "unknown"),
                            label=str(item.get("label") or item.get("event_type") or "model_event"),
                            started_at=item.get("ts"),
                            duration_seconds=float(item.get("duration_seconds") or 0) if item.get("duration_seconds") is not None else None,
                            details={"model": item.get("model"), "artifact": item.get("artifact"), "details": item.get("details")},
                        )
                    )

            checks = _read_json(run_dir / "check_results.json")
            if checks:
                for item in checks.get("results", []) or []:
                    if not isinstance(item, dict):
                        continue
                    events.append(
                        AgentEvent(
                            run_id=run_id,
                            event_type=f"check:{item.get('step', 'unknown')}",
                            status=str(item.get("status") or "unknown"),
                            label=str(item.get("step") or "check"),
                            duration_seconds=float((item.get("result") or {}).get("duration_seconds") or 0),
                            details={"returncode": (item.get("result") or {}).get("returncode")},
                        )
                    )
        return events

    def write_events(self, events: list[AgentEvent]) -> dict[str, str]:
        json_path = self.output_dir / "agent_events.json"
        jsonl_path = self.output_dir / "agent_events.jsonl"
        csv_path = self.output_dir / "agent_events.csv"
        json_path.write_text(json.dumps([e.to_dict() for e in events], ensure_ascii=False, indent=2), encoding="utf-8")
        jsonl_path.write_text("\n".join(json.dumps(e.to_dict(), ensure_ascii=False) for e in events) + ("\n" if events else ""), encoding="utf-8")
        with csv_path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=["run_id", "event_type", "status", "label", "started_at", "ended_at", "duration_seconds"])
            writer.writeheader()
            for e in events:
                d = e.to_dict()
                d.pop("details", None)
                writer.writerow(d)
        return {"json": str(json_path), "jsonl": str(jsonl_path), "csv": str(csv_path)}

    def write_mermaid(self, events: list[AgentEvent]) -> dict[str, str]:
        flow = self._mermaid_flow(events)
        sequence = self._mermaid_sequence(events)
        state = self._mermaid_state(events)
        files = {
            "agent_flow_mmd": self.output_dir / "agent_flow.mmd",
            "agent_sequence_mmd": self.output_dir / "agent_sequence.mmd",
            "agent_state_mmd": self.output_dir / "agent_state.mmd",
        }
        files["agent_flow_mmd"].write_text(flow, encoding="utf-8")
        files["agent_sequence_mmd"].write_text(sequence, encoding="utf-8")
        files["agent_state_mmd"].write_text(state, encoding="utf-8")
        html_files = {}
        for key, path in files.items():
            html = self._mermaid_html(path.stem, path.read_text(encoding="utf-8"))
            html_path = path.with_suffix(".html")
            html_path.write_text(html, encoding="utf-8")
            html_files[key.replace("_mmd", "_html")] = html_path
        return {**{k: str(v) for k, v in files.items()}, **{k: str(v) for k, v in html_files.items()}}

    def compile_mermaid(self, mmd_paths: list[str | Path], output_format: str = "svg") -> dict[str, Any]:
        mmdc = shutil.which("mmdc")
        results: list[dict[str, Any]] = []
        if not mmdc:
            return {"ok": False, "error": "mmdc が見つかりません。npm i -g @mermaid-js/mermaid-cli を実行してください。", "results": []}
        for raw_path in mmd_paths:
            path = Path(raw_path)
            out = path.with_suffix(f".{output_format}")
            cmd = [mmdc, "-i", str(path), "-o", str(out), "-b", "transparent"]
            proc = subprocess.run(cmd, text=True, capture_output=True, timeout=60)
            results.append({"input": str(path), "output": str(out), "returncode": proc.returncode, "stdout": proc.stdout[-1000:], "stderr": proc.stderr[-1000:], "ok": proc.returncode == 0})
        return {"ok": all(r["ok"] for r in results), "mmdc": mmdc, "results": results}

    def write_graphs(self, events: list[AgentEvent]) -> dict[str, str]:
        timeline_path = self.output_dir / "agent_timeline.html"
        status_path = self.output_dir / "run_status_graph.html"
        duration_path = self.output_dir / "duration_graph.html"
        run_events = [e for e in events if not e.event_type.startswith("browser:") and not e.event_type.startswith("check:")]
        x = [e.run_id for e in run_events]
        y = [1 for _ in run_events]
        colors = [e.status for e in run_events]
        fig = go.Figure(data=[go.Bar(x=x, y=y, text=colors, hovertext=[e.label for e in run_events])])
        fig.update_layout(title="Run status graph", xaxis_title="run_id", yaxis_title="count")
        fig.write_html(status_path, include_plotlyjs="cdn")

        dur_events = [e for e in events if e.duration_seconds is not None]
        fig2 = go.Figure(data=[go.Scatter(x=[e.started_at or e.run_id for e in dur_events], y=[e.duration_seconds for e in dur_events], mode="lines+markers", text=[e.label for e in dur_events])])
        fig2.update_layout(title="Agent action duration trend", xaxis_title="time/run", yaxis_title="duration seconds")
        fig2.write_html(duration_path, include_plotlyjs="cdn")

        fig3 = go.Figure(data=[go.Scatter(x=list(range(len(events))), y=[e.duration_seconds or 0 for e in events], mode="markers+lines", text=[f"{e.run_id}<br>{e.event_type}<br>{e.status}" for e in events])])
        fig3.update_layout(title="Agent behavior timeline", xaxis_title="event order", yaxis_title="duration seconds")
        fig3.write_html(timeline_path, include_plotlyjs="cdn")
        return {"timeline_html": str(timeline_path), "status_html": str(status_path), "duration_html": str(duration_path)}

    def generate(self, limit: int = 50, compile_mmd: bool = False, output_format: str = "svg") -> dict[str, Any]:
        events = self.collect_events(limit=limit)
        event_files = self.write_events(events)
        mmd_files = self.write_mermaid(events)
        graph_files = self.write_graphs(events)
        compile_result: dict[str, Any] = {"ok": None, "skipped": True}
        if compile_mmd:
            compile_result = self.compile_mermaid([
                mmd_files["agent_flow_mmd"],
                mmd_files["agent_sequence_mmd"],
                mmd_files["agent_state_mmd"],
            ], output_format=output_format)
        summary = {
            "created_at": _utc_now(),
            "event_count": len(events),
            "run_count": len({e.run_id for e in events}),
            "event_type_counts": self._count_by(events, "event_type"),
            "status_counts": self._count_by(events, "status"),
        }
        summary_path = self.output_dir / "agent_visualization_summary.json"
        summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
        return {
            "summary": summary,
            "files": {**event_files, **mmd_files, **graph_files, "summary_json": str(summary_path)},
            "compile": compile_result,
        }

    @staticmethod
    def _count_by(events: list[AgentEvent], attr: str) -> dict[str, int]:
        counts: dict[str, int] = {}
        for e in events:
            key = str(getattr(e, attr))
            counts[key] = counts.get(key, 0) + 1
        return counts

    def _mermaid_flow(self, events: list[AgentEvent]) -> str:
        lines = ["flowchart TD", "  U[User / Operator] --> CLI[loto-harness CLI]", "  CLI --> LAB[Loto Harness Lab]", "  LAB --> RUNS[(runs/)]", "  LAB --> REPORTS[(reports/)]", "  LAB --> BROWSER[Browser Recorder]", "  LAB --> METRICS[Metrics Collector]", "  LAB --> DASH[Streamlit Dashboard]", "  LAB --> MODEL[Ollama Model Runner]"]
        recent_runs = []
        for e in events:
            if e.event_type.startswith("browser:") or e.event_type.startswith("check:"):
                continue
            if e.run_id not in recent_runs:
                recent_runs.append(e.run_id)
            if len(recent_runs) >= 8:
                break
        for i, run_id in enumerate(recent_runs):
            safe = _safe_text(run_id, 60)
            lines.append(f"  RUNS --> R{i}[{safe}]")
        lines.append("  MODEL --> MPROMPT[prompt.md]")
        lines.append("  MODEL --> MOUT[model outputs]")
        lines.append("  MODEL --> MEVIDENCE[model_evidence.json]")
        lines.append("  BROWSER --> SHOT[Screenshot PNG]")
        lines.append("  BROWSER --> HTML[HTML Snapshot]")
        lines.append("  BROWSER --> TRACE[Playwright trace.zip]")
        lines.append("  METRICS --> CSV[metrics_timeseries.csv]")
        lines.append("  METRICS --> OBS[observability_report.html]")
        return "\n".join(lines) + "\n"

    def _mermaid_sequence(self, events: list[AgentEvent]) -> str:
        lines = ["sequenceDiagram", "  participant User", "  participant CLI as loto-harness", "  participant Lab", "  participant Browser", "  participant Reports"]
        last_runs = []
        for e in events:
            if e.run_id not in last_runs:
                last_runs.append(e.run_id)
        for run_id in last_runs[-8:]:
            run_events = [e for e in events if e.run_id == run_id]
            label = _safe_text(run_id, 60)
            lines.append(f"  User->>CLI: run {label}")
            lines.append("  CLI->>Lab: create run_record")
            for e in run_events[:10]:
                target = "Browser" if e.event_type.startswith("browser") else "Lab"
                lines.append(f"  Lab->>{target}: {_safe_text(e.event_type + ' ' + e.status, 80)}")
            lines.append("  Lab->>Reports: write artifacts")
        return "\n".join(lines) + "\n"

    def _mermaid_state(self, events: list[AgentEvent]) -> str:
        statuses = self._count_by(events, "status")
        lines = ["stateDiagram-v2", "  [*] --> created", "  created --> running", "  running --> passed", "  running --> failed", "  passed --> reported", "  failed --> diagnosed", "  diagnosed --> running", "  reported --> [*]"]
        for status, count in statuses.items():
            lines.append(f"  note right of {_safe_text(status, 20)}: {count} events")
        return "\n".join(lines) + "\n"

    @staticmethod
    def _mermaid_html(title: str, mmd: str) -> str:
        escaped = mmd.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        return f"""<!doctype html>
<html lang=\"ja\">
<head>
  <meta charset=\"utf-8\" />
  <title>{title}</title>
  <script type=\"module\">
    import mermaid from 'https://cdn.jsdelivr.net/npm/mermaid@10/dist/mermaid.esm.min.mjs';
    mermaid.initialize({{ startOnLoad: true, securityLevel: 'loose' }});
  </script>
</head>
<body>
  <h1>{title}</h1>
  <pre class=\"mermaid\">{escaped}</pre>
</body>
</html>
"""

from __future__ import annotations

import json
import re
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import plotly.graph_objects as go

from loto_harness_lab.config_loader import ConfigLoader
from loto_harness_lab.context.context_builder import ContextBuilder
from loto_harness_lab.evaluation.rubric_grader import simple_rubric_score
from loto_harness_lab.observability.run_artifact_store import RunArtifactStore
from loto_harness_lab.reports.markdown_reporter import render_run_report
from loto_harness_lab.runners.ollama_runner import OllamaRunner


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def safe_name(value: str) -> str:
    return re.sub(r"[^A-Za-z0-9_.-]+", "_", value.strip())[:80] or "model"


@dataclass
class EvidenceEvent:
    ts: str
    run_id: str
    event_type: str
    status: str
    label: str
    model: str | None = None
    duration_seconds: float | None = None
    artifact: str | None = None
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "ts": self.ts,
            "run_id": self.run_id,
            "event_type": self.event_type,
            "status": self.status,
            "label": self.label,
            "model": self.model,
            "duration_seconds": self.duration_seconds,
            "artifact": self.artifact,
            "details": self.details,
        }


class ModelEvidenceRunner:
    """Ollamaモデル実行と作業証跡の保存・可視化を行う。"""

    def __init__(self) -> None:
        self.loader = ConfigLoader()
        self.cfg = self.loader.load_all()
        self.paths = self.loader.ensure_dirs()
        self.store = RunArtifactStore(self.paths.runs_dir)

    def run(
        self,
        prompt: str,
        models: list[str],
        context_files: list[str] | None = None,
        system: str | None = None,
        temperature: float = 0.1,
        max_tokens: int = 2048,
        visualize: bool = True,
    ) -> dict[str, Any]:
        context_files = context_files or []
        run = self.store.create_run("model_execute", str(self.paths.target_project), str(self.paths.lab_dir), "model")
        run_dir = self.store.run_dir(run.run_id)
        evidence_dir = run_dir / "model_evidence"
        evidence_dir.mkdir(parents=True, exist_ok=True)
        events: list[EvidenceEvent] = []
        events.append(EvidenceEvent(utc_now(), run.run_id, "run_created", "passed", "model execution run created"))

        bundle = ContextBuilder(self.paths.target_project).build(prompt, context_files)
        full_prompt = ContextBuilder(self.paths.target_project).to_prompt_context(bundle)
        system_prompt = system or getattr(self.cfg.prompts, "ollama_review_system", "You are a careful engineering reviewer.")
        prompt_path = evidence_dir / "prompt.md"
        prompt_path.write_text(full_prompt, encoding="utf-8")
        events.append(EvidenceEvent(utc_now(), run.run_id, "context_built", "passed", "context bundle created", artifact=str(prompt_path), details={"context_files": context_files, "chars": len(full_prompt)}))

        runner = OllamaRunner(self.cfg.ollama.base_url, self.cfg.ollama.timeout_seconds)
        results: list[dict[str, Any]] = []
        for model in models:
            mname = safe_name(model)
            events.append(EvidenceEvent(utc_now(), run.run_id, "model_call_started", "running", f"call {model}", model=model))
            res = runner.chat(model, full_prompt, system=system_prompt, temperature=temperature, max_tokens=max_tokens)
            row = res.to_dict()
            if res.content:
                row.update(simple_rubric_score(res.content))
            response_path = evidence_dir / f"response_{mname}.md"
            result_path = evidence_dir / f"result_{mname}.json"
            response_path.write_text(res.content or f"ERROR: {res.error}", encoding="utf-8")
            result_path.write_text(json.dumps(row, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
            events.append(EvidenceEvent(
                utc_now(),
                run.run_id,
                "model_call_finished",
                "passed" if res.ok else "failed",
                f"{model} duration={res.duration_seconds}s",
                model=model,
                duration_seconds=res.duration_seconds,
                artifact=str(response_path),
                details={"ok": res.ok, "error": res.error, "rubric_score": row.get("rubric_score")},
            ))
            results.append({**row, "response_path": str(response_path), "result_path": str(result_path)})

        ok_count = sum(1 for r in results if r.get("ok"))
        total_duration = round(sum(float(r.get("duration_seconds") or 0) for r in results), 4)
        scores = [float(r["rubric_score"]) for r in results if isinstance(r.get("rubric_score"), (int, float))]
        mean_rubric = round(sum(scores) / len(scores), 4) if scores else None
        status = "passed" if results and ok_count == len(results) else "failed"
        events.append(EvidenceEvent(utc_now(), run.run_id, "run_completed", status, f"ok={ok_count}/{len(results)}", duration_seconds=total_duration))

        evidence = {
            "run_id": run.run_id,
            "task": "model_execute",
            "status": status,
            "created_at": utc_now(),
            "prompt": prompt,
            "context_files": context_files,
            "models": models,
            "temperature": temperature,
            "max_tokens": max_tokens,
            "summary": {
                "model_count": len(results),
                "ok_count": ok_count,
                "failed_count": len(results) - ok_count,
                "total_duration_seconds": total_duration,
                "mean_rubric_score": mean_rubric,
            },
            "results": results,
            "events": [e.to_dict() for e in events],
        }
        evidence_json = evidence_dir / "model_evidence.json"
        evidence_json.write_text(json.dumps(evidence, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        events_jsonl = evidence_dir / "evidence_events.jsonl"
        events_jsonl.write_text("\n".join(json.dumps(e.to_dict(), ensure_ascii=False) for e in events) + "\n", encoding="utf-8")

        files = {"model_evidence_json": str(evidence_json), "evidence_events_jsonl": str(events_jsonl), "prompt_md": str(prompt_path)}
        if visualize:
            files.update(self._write_visuals(evidence_dir, evidence))
        report = render_run_report(run.run_id, "Model Execution Evidence Report", {"summary": evidence["summary"], "models": models, "files": files})
        report_path = self.store.write_text(run.run_id, "report.md", report)
        artifacts = [*files.values(), str(report_path)]
        self.store.update_run(
            run.run_id,
            status=status,
            metrics={
                "model_count": len(results),
                "model_ok_count": ok_count,
                "model_failed_count": len(results) - ok_count,
                "total_duration_seconds": total_duration,
                "mean_rubric_score": mean_rubric,
            },
            artifacts=artifacts,
        )
        return {"run_id": run.run_id, "status": status, "summary": evidence["summary"], "files": files, "results": results, "report_path": str(report_path)}

    def _write_visuals(self, evidence_dir: Path, evidence: dict[str, Any]) -> dict[str, str]:
        files: dict[str, str] = {}
        events = evidence.get("events") or []
        models = evidence.get("results") or []
        flow_mmd = evidence_dir / "model_work_flow.mmd"
        sequence_mmd = evidence_dir / "model_work_sequence.mmd"
        flow_mmd.write_text(self._flow_mmd(evidence), encoding="utf-8")
        sequence_mmd.write_text(self._sequence_mmd(evidence), encoding="utf-8")
        files["model_work_flow_mmd"] = str(flow_mmd)
        files["model_work_sequence_mmd"] = str(sequence_mmd)
        flow_html = flow_mmd.with_suffix(".html")
        seq_html = sequence_mmd.with_suffix(".html")
        flow_html.write_text(self._mermaid_html("model_work_flow", flow_mmd.read_text(encoding="utf-8")), encoding="utf-8")
        seq_html.write_text(self._mermaid_html("model_work_sequence", sequence_mmd.read_text(encoding="utf-8")), encoding="utf-8")
        files["model_work_flow_html"] = str(flow_html)
        files["model_work_sequence_html"] = str(seq_html)

        dur_path = evidence_dir / "model_duration_graph.html"
        fig = go.Figure(data=[go.Bar(x=[r.get("model") for r in models], y=[r.get("duration_seconds") or 0 for r in models], text=["OK" if r.get("ok") else "FAILED" for r in models])])
        fig.update_layout(title="Model execution duration", xaxis_title="model", yaxis_title="seconds")
        fig.write_html(dur_path, include_plotlyjs="cdn")
        files["model_duration_graph_html"] = str(dur_path)

        timeline_path = evidence_dir / "model_evidence_timeline.html"
        fig2 = go.Figure(data=[go.Scatter(x=list(range(len(events))), y=[e.get("duration_seconds") or 0 for e in events], mode="markers+lines", text=[f"{e.get('event_type')}<br>{e.get('status')}<br>{e.get('label')}" for e in events])])
        fig2.update_layout(title="Model evidence timeline", xaxis_title="event order", yaxis_title="duration seconds")
        fig2.write_html(timeline_path, include_plotlyjs="cdn")
        files["model_evidence_timeline_html"] = str(timeline_path)
        return files

    @staticmethod
    def _flow_mmd(evidence: dict[str, Any]) -> str:
        lines = ["flowchart TD", "  U[User] --> CLI[loto-harness model-run]", "  CLI --> CTX[Context Builder]", "  CTX --> PROMPT[prompt.md]", "  PROMPT --> OLLAMA[Ollama API]", "  OLLAMA --> OUT[Model outputs]", "  OUT --> EVIDENCE[model_evidence.json]", "  EVIDENCE --> GRAPH[HTML graphs / MMD]", "  GRAPH --> WEBAPP[Streamlit WebApp]"]
        for i, r in enumerate(evidence.get("results") or []):
            status = "OK" if r.get("ok") else "FAILED"
            model = str(r.get("model") or "model").replace('"', '')[:60]
            lines.append(f"  OLLAMA --> M{i}[{model} {status}]")
            lines.append(f"  M{i} --> OUT")
        return "\n".join(lines) + "\n"

    @staticmethod
    def _sequence_mmd(evidence: dict[str, Any]) -> str:
        lines = ["sequenceDiagram", "  participant User", "  participant CLI", "  participant Context", "  participant Ollama", "  participant Store", "  participant WebApp", "  User->>CLI: model-run", "  CLI->>Context: build prompt/context", "  Context-->>CLI: prompt.md"]
        for r in evidence.get("results") or []:
            model = str(r.get("model") or "model")[:80]
            lines.append(f"  CLI->>Ollama: chat {model}")
            lines.append(f"  Ollama-->>CLI: {'ok' if r.get('ok') else 'error'} {r.get('duration_seconds')}s")
            lines.append("  CLI->>Store: save response/result/evidence")
        lines.append("  Store->>WebApp: load evidence artifacts")
        return "\n".join(lines) + "\n"

    @staticmethod
    def _mermaid_html(title: str, mmd: str) -> str:
        escaped = mmd.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")
        return f"""<!doctype html>
<html lang=\"ja\"><head><meta charset=\"utf-8\" /><title>{title}</title>
<script type=\"module\">import mermaid from 'https://cdn.jsdelivr.net/npm/mermaid@10/dist/mermaid.esm.min.mjs'; mermaid.initialize({{startOnLoad:true, securityLevel:'loose'}});</script>
</head><body><h1>{title}</h1><pre class=\"mermaid\">{escaped}</pre></body></html>
"""

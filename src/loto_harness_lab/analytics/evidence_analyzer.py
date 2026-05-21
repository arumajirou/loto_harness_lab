from __future__ import annotations

import csv
import json
import math
import re
from collections import Counter
from dataclasses import dataclass, field
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import plotly.graph_objects as go


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def read_json(path: Path) -> dict[str, Any]:
    if not path.exists():
        return {}
    try:
        return json.loads(path.read_text(encoding="utf-8", errors="ignore"))
    except Exception:
        return {}


def safe_float(value: Any) -> float | None:
    try:
        if value is None or value == "":
            return None
        v = float(value)
        if math.isnan(v) or math.isinf(v):
            return None
        return v
    except Exception:
        return None


def word_count(text: str) -> int:
    if not text:
        return 0
    return len(re.findall(r"\w+", text, flags=re.UNICODE))


ERROR_PATTERNS = ["internal server error", "streamlitapiexception", "traceback"]


def has_error_pattern(text: str) -> bool:
    lowered = (text or "").lower()
    return any(p in lowered for p in ERROR_PATTERNS)


@dataclass
class EvidenceRun:
    run_id: str
    task: str
    status: str
    started_at: str | None
    duration_seconds: float | None
    evidence_type: str = "unknown"
    model_count: int = 0
    ok_count: int = 0
    failed_count: int = 0
    browser_screenshot_count: int = 0
    browser_trace_count: int = 0
    html_snapshot_count: int = 0
    artifact_count: int = 0
    evidence_score: float = 0.0
    quality_level: str = "unknown"
    primary_path: str = ""
    error_flags: list[str] = field(default_factory=list)
    score_breakdown: dict[str, float] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "run_id": self.run_id,
            "task": self.task,
            "status": self.status,
            "started_at": self.started_at,
            "duration_seconds": self.duration_seconds,
            "evidence_type": self.evidence_type,
            "model_count": self.model_count,
            "ok_count": self.ok_count,
            "failed_count": self.failed_count,
            "browser_screenshot_count": self.browser_screenshot_count,
            "browser_trace_count": self.browser_trace_count,
            "html_snapshot_count": self.html_snapshot_count,
            "artifact_count": self.artifact_count,
            "evidence_score": self.evidence_score,
            "quality_level": self.quality_level,
            "primary_path": self.primary_path,
            "error_flags": ";".join(self.error_flags),
            "score_breakdown": json.dumps(self.score_breakdown, ensure_ascii=False),
        }


class EvidenceAnalyzer:
    """Run配下のモデル実行・ブラウザ記録・レポート証跡を横断分析する。"""

    def __init__(self, runs_dir: str | Path, reports_dir: str | Path) -> None:
        self.runs_dir = Path(runs_dir)
        self.reports_dir = Path(reports_dir)
        self.output_dir = self.reports_dir / "evidence_cockpit"
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def collect_runs(self, limit: int = 100) -> list[EvidenceRun]:
        if not self.runs_dir.exists():
            return []
        rows: list[EvidenceRun] = []
        for run_dir in sorted([p for p in self.runs_dir.iterdir() if p.is_dir()], key=lambda p: p.name, reverse=True)[:limit]:
            record = read_json(run_dir / "run_record.json")
            model_ev_path = run_dir / "model_evidence" / "model_evidence.json"
            model_ev = read_json(model_ev_path)
            browser_json = read_json(run_dir / "app_screen_capture.json") or read_json(run_dir / "browser_recording.json")
            browser_screens = read_json(run_dir / "browser_screenshots.json")
            browser_error = read_json(run_dir / "browser_error.json")
            artifacts = list(run_dir.rglob("*"))
            files = [p for p in artifacts if p.is_file()]
            screenshots = [p for p in files if p.suffix.lower() == ".png" and "screenshots" in p.parts]
            traces = [p for p in files if p.name == "trace.zip"]
            htmls = [p for p in files if p.suffix.lower() == ".html"]
            evidence_type = "model" if model_ev else "browser" if (browser_json or browser_screens or browser_error or screenshots or traces) else "generic"
            task = str(model_ev.get("task") or record.get("task") or "unknown")
            if model_ev:
                task = "model_execute"
            elif evidence_type == "browser":
                task = str(record.get("task") or "browser_record")
            status = str(model_ev.get("status") or record.get("status") or ("failed" if browser_error else "created"))
            summary = model_ev.get("summary") if isinstance(model_ev.get("summary"), dict) else {}
            duration = safe_float(summary.get("total_duration_seconds")) or safe_float(record.get("metrics", {}).get("total_duration_seconds") if isinstance(record.get("metrics"), dict) else None)
            if duration is None and browser_json:
                duration = safe_float(browser_json.get("duration_seconds"))
            if duration is None and browser_screens:
                vals = [safe_float(x.get("duration_seconds")) for x in browser_screens.get("results", []) if isinstance(x, dict)]
                duration = sum(v for v in vals if v is not None) if vals else None
            row = EvidenceRun(
                run_id=run_dir.name,
                task=task,
                status=status,
                started_at=str(record.get("started_at") or model_ev.get("created_at") or browser_json.get("started_at") or ""),
                duration_seconds=duration,
                evidence_type=evidence_type,
                model_count=int(summary.get("model_count") or len(model_ev.get("results", []) or []) or 0),
                ok_count=int(summary.get("ok_count") or (1 if browser_json.get("ok") is True else 0)),
                failed_count=int(summary.get("failed_count") or (1 if browser_json.get("ok") is False else 0)),
                browser_screenshot_count=len(screenshots),
                browser_trace_count=len(traces),
                html_snapshot_count=len(htmls),
                artifact_count=len(files),
                primary_path=str(model_ev_path if model_ev_path.exists() else run_dir),
            )
            row.error_flags = self._error_flags(run_dir, browser_json, browser_error)
            row.evidence_score, row.score_breakdown = self._score(row, model_ev, browser_json, browser_screens, browser_error)
            row.quality_level = self._quality_level(row.evidence_score, row.error_flags)
            rows.append(row)
        return rows

    def _error_flags(self, run_dir: Path, browser_json: dict[str, Any], browser_error: dict[str, Any]) -> list[str]:
        flags: list[str] = []
        text_parts = [json.dumps(browser_json, ensure_ascii=False), json.dumps(browser_error, ensure_ascii=False)]
        for html in run_dir.rglob("html/*.html"):
            text_parts.append(html.read_text(encoding="utf-8", errors="ignore")[:20000])
        text = "\n".join(text_parts)
        if "internal server error" in text.lower():
            flags.append("internal_server_error")
        if "streamlitapiexception" in text.lower():
            flags.append("streamlit_api_exception")
        if "traceback" in text.lower():
            flags.append("traceback")
        if browser_error:
            flags.append("browser_error")
        return sorted(set(flags))

    def _score(self, row: EvidenceRun, model_ev: dict[str, Any], browser_json: dict[str, Any], browser_screens: dict[str, Any], browser_error: dict[str, Any]) -> tuple[float, dict[str, float]]:
        score = 0.0
        b: dict[str, float] = {}
        def add(key: str, value: float) -> None:
            nonlocal score
            score += value
            b[key] = b.get(key, 0.0) + value

        if row.status == "passed":
            add("status_passed", 20 if row.evidence_type in {"model", "browser"} else 15)
        elif row.status == "failed":
            add("status_failed", 0)
        else:
            add("status_other", 5)

        if row.evidence_type == "model":
            add("model_evidence_json", 15)
            if (Path(row.primary_path).parent / "prompt.md").exists():
                add("prompt", 10)
            if row.model_count:
                add("model_results", min(20, row.model_count * 7))
            if (Path(row.primary_path).parent / "evidence_events.jsonl").exists() or model_ev.get("events"):
                add("model_events", 15)
            if list((Path(row.primary_path).parent).glob("*.mmd")):
                add("mmd", 10)
            if list((Path(row.primary_path).parent).glob("*.html")):
                add("html_graphs", 10)
            if row.failed_count:
                add("failed_model_penalty", -10)
        elif row.evidence_type == "browser":
            if browser_json or browser_screens:
                add("browser_manifest", 20)
            if row.browser_screenshot_count:
                add("screenshots", min(25, row.browser_screenshot_count * 6))
            if row.browser_trace_count:
                add("trace", 20)
            if row.html_snapshot_count:
                add("html_snapshots", min(15, row.html_snapshot_count * 3))
        else:
            add("generic_artifacts", min(30, row.artifact_count))

        if row.error_flags:
            penalty = -45 if "internal_server_error" in row.error_flags else -20
            add("error_penalty", penalty)
        if browser_error:
            add("browser_error_penalty", -10)
        return round(max(0, min(score, 100)), 2), b

    @staticmethod
    def _quality_level(score: float, flags: list[str] | None = None) -> str:
        if flags:
            return "error"
        if score >= 80:
            return "excellent"
        if score >= 60:
            return "good"
        if score >= 40:
            return "partial"
        if score > 0:
            return "weak"
        return "missing"

    def collect_model_outputs(self, limit: int = 100) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        for run_dir in sorted([p for p in self.runs_dir.iterdir() if p.is_dir()], key=lambda p: p.name, reverse=True)[:limit] if self.runs_dir.exists() else []:
            ev_path = run_dir / "model_evidence" / "model_evidence.json"
            ev = read_json(ev_path)
            if not ev:
                continue
            for result in ev.get("results", []) or []:
                if not isinstance(result, dict):
                    continue
                response_path = Path(result.get("response_path") or "")
                text = response_path.read_text(encoding="utf-8", errors="ignore") if response_path.exists() else str(result.get("content") or "")
                rows.append({
                    "run_id": run_dir.name,
                    "model": result.get("model"),
                    "ok": bool(result.get("ok")),
                    "duration_seconds": safe_float(result.get("duration_seconds")),
                    "rubric_score": safe_float(result.get("rubric_score")),
                    "word_count": word_count(text),
                    "response_path": str(response_path) if response_path.exists() else "",
                    "preview": text[:500],
                })
        return rows

    def collect_browser_artifacts(self, limit: int = 100) -> list[dict[str, Any]]:
        rows: list[dict[str, Any]] = []
        run_dirs = sorted([p for p in self.runs_dir.iterdir() if p.is_dir()], key=lambda p: p.name, reverse=True)[:limit] if self.runs_dir.exists() else []
        for run_dir in run_dirs:
            row_flags = self._error_flags(run_dir, read_json(run_dir / "app_screen_capture.json"), read_json(run_dir / "browser_error.json"))
            for shot in sorted(run_dir.rglob("screenshots/*.png")):
                rows.append({"run_id": run_dir.name, "type": "screenshot", "path": str(shot), "name": shot.name, "size_bytes": shot.stat().st_size, "error_flags": ";".join(row_flags)})
            for trace in sorted(run_dir.rglob("trace.zip")):
                rows.append({"run_id": run_dir.name, "type": "trace", "path": str(trace), "name": trace.name, "size_bytes": trace.stat().st_size, "error_flags": ";".join(row_flags)})
            for html in sorted(run_dir.rglob("html/*.html")):
                rows.append({"run_id": run_dir.name, "type": "html", "path": str(html), "name": html.name, "size_bytes": html.stat().st_size, "error_flags": ";".join(row_flags)})
        return rows

    def summarize(self, runs: list[EvidenceRun], model_outputs: list[dict[str, Any]], browser_artifacts: list[dict[str, Any]]) -> dict[str, Any]:
        status_counts = Counter(r.status for r in runs)
        task_counts = Counter(r.task for r in runs)
        quality_counts = Counter(r.quality_level for r in runs)
        type_counts = Counter(r.evidence_type for r in runs)
        error_flag_counts = Counter(flag for r in runs for flag in r.error_flags)
        model_counts = Counter(str(r.get("model")) for r in model_outputs if r.get("model"))
        scores = [r.evidence_score for r in runs]
        duration_values = [r.duration_seconds for r in runs if r.duration_seconds is not None]
        return {
            "created_at": utc_now(),
            "run_count": len(runs),
            "model_output_count": len(model_outputs),
            "browser_artifact_count": len(browser_artifacts),
            "screenshot_count": sum(1 for a in browser_artifacts if a["type"] == "screenshot"),
            "trace_count": sum(1 for a in browser_artifacts if a["type"] == "trace"),
            "status_counts": dict(status_counts),
            "task_counts": dict(task_counts),
            "quality_counts": dict(quality_counts),
            "evidence_type_counts": dict(type_counts),
            "error_flag_counts": dict(error_flag_counts),
            "model_counts": dict(model_counts),
            "mean_evidence_score": round(sum(scores) / len(scores), 2) if scores else None,
            "mean_duration_seconds": round(sum(duration_values) / len(duration_values), 4) if duration_values else None,
            "recommendations": self.recommendations(runs, model_outputs, browser_artifacts),
        }

    def recommendations(self, runs: list[EvidenceRun], model_outputs: list[dict[str, Any]], browser_artifacts: list[dict[str, Any]]) -> list[str]:
        recs: list[str] = []
        if not runs:
            return ["model-run、browser-record、collect-metrics を実行して証跡を作成してください。"]
        err = [r for r in runs if r.error_flags]
        if err:
            recs.append(f"Internal Server Error等のエラー証跡runが{len(err)}件あります。pack-upload --exclude-failed-browser で外部共有から除外できます。")
        if any(r.status == "created" for r in runs):
            recs.append("status=created のrunがあります。完了時に passed/failed へ正規化すると品質KPIが安定します。")
        if not model_outputs:
            recs.append("モデル出力証跡がありません。loto-harness model-run --visualize を実行してください。")
        if not any(a["type"] == "screenshot" for a in browser_artifacts):
            recs.append("画面証跡がありません。browser-record --full-page でUIを保存してください。")
        if not any(a["type"] == "trace" for a in browser_artifacts):
            recs.append("Playwright trace.zip がありません。UI操作の再現性を高めるため trace を保存してください。")
        weak = [r for r in runs if r.evidence_score < 60]
        if weak:
            recs.append(f"証跡品質60点未満のrunが{len(weak)}件あります。prompt/response/events/screenshots/mmdの不足を確認してください。")
        if not recs:
            recs.append("証跡は良好です。次は複数モデル比較・スクリーンショット差分・統計検定を増やしてください。")
        return recs

    def write_csv(self, path: Path, rows: list[dict[str, Any]]) -> None:
        if not rows:
            path.write_text("", encoding="utf-8")
            return
        fields = list(rows[0].keys())
        with path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)

    def write_graphs(self, runs: list[EvidenceRun], model_outputs: list[dict[str, Any]], browser_artifacts: list[dict[str, Any]]) -> dict[str, str]:
        files: dict[str, str] = {}
        # Evidence score bar with error color
        score_path = self.output_dir / "evidence_score_graph.html"
        colors = ["crimson" if r.quality_level == "error" else "seagreen" if r.quality_level == "excellent" else "orange" if r.evidence_score < 60 else "steelblue" for r in runs]
        fig = go.Figure(data=[go.Bar(x=[r.run_id for r in runs], y=[r.evidence_score for r in runs], text=[r.quality_level for r in runs], marker={"color": colors})])
        fig.update_layout(title="Evidence Quality Score", xaxis_title="run_id", yaxis_title="score 0-100")
        fig.write_html(score_path, include_plotlyjs="cdn")
        files["evidence_score_graph_html"] = str(score_path)
        # Model comparison
        model_path = self.output_dir / "model_comparison_graph.html"
        fig2 = go.Figure()
        if model_outputs:
            fig2.add_trace(go.Bar(x=[r.get("model") for r in model_outputs], y=[r.get("duration_seconds") or 0 for r in model_outputs], name="duration_seconds"))
            fig2.add_trace(go.Scatter(x=[r.get("model") for r in model_outputs], y=[r.get("rubric_score") or 0 for r in model_outputs], name="rubric_score", yaxis="y2", mode="markers+lines"))
            fig2.update_layout(title="Model Output Comparison", yaxis_title="duration seconds", yaxis2={"title": "rubric", "overlaying": "y", "side": "right"})
        else:
            fig2.update_layout(title="Model Output Comparison - no data")
        fig2.write_html(model_path, include_plotlyjs="cdn")
        files["model_comparison_graph_html"] = str(model_path)
        # Artifact sankey
        sankey_path = self.output_dir / "evidence_sankey.html"
        label = ["Runs", "Model outputs", "Screenshots", "Trace", "HTML", "Reports/WebApp"]
        screenshot_count = sum(1 for a in browser_artifacts if a["type"] == "screenshot")
        trace_count = sum(1 for a in browser_artifacts if a["type"] == "trace")
        html_count = sum(1 for a in browser_artifacts if a["type"] == "html")
        fig3 = go.Figure(data=[go.Sankey(node={"label": label}, link={"source": [0,0,0,0,1,2,3,4], "target": [1,2,3,4,5,5,5,5], "value": [len(model_outputs), screenshot_count, trace_count, html_count, len(model_outputs), screenshot_count, trace_count, html_count]})])
        fig3.update_layout(title="Evidence Artifact Flow")
        fig3.write_html(sankey_path, include_plotlyjs="cdn")
        files["evidence_sankey_html"] = str(sankey_path)
        # Heatmap-like matrix table
        heatmap_path = self.output_dir / "evidence_matrix_heatmap.html"
        z = [[r.model_count, r.browser_screenshot_count, r.browser_trace_count, r.html_snapshot_count, r.evidence_score] for r in runs]
        fig4 = go.Figure(data=go.Heatmap(z=z, x=["models", "screenshots", "traces", "html", "score"], y=[r.run_id for r in runs], colorscale="Viridis"))
        fig4.update_layout(title="Evidence Matrix Heatmap")
        fig4.write_html(heatmap_path, include_plotlyjs="cdn")
        files["evidence_matrix_heatmap_html"] = str(heatmap_path)
        return files

    def generate(self, limit: int = 100) -> dict[str, Any]:
        runs = self.collect_runs(limit=limit)
        model_outputs = self.collect_model_outputs(limit=limit)
        browser_artifacts = self.collect_browser_artifacts(limit=limit)
        summary = self.summarize(runs, model_outputs, browser_artifacts)
        run_rows = [r.to_dict() for r in runs]
        browser_rows = browser_artifacts
        self.write_csv(self.output_dir / "evidence_matrix.csv", run_rows)
        self.write_csv(self.output_dir / "model_outputs.csv", model_outputs)
        self.write_csv(self.output_dir / "browser_artifacts.csv", browser_rows)
        (self.output_dir / "evidence_matrix.json").write_text(json.dumps(run_rows, ensure_ascii=False, indent=2), encoding="utf-8")
        (self.output_dir / "model_outputs.json").write_text(json.dumps(model_outputs, ensure_ascii=False, indent=2), encoding="utf-8")
        (self.output_dir / "browser_artifacts.json").write_text(json.dumps(browser_rows, ensure_ascii=False, indent=2), encoding="utf-8")
        graph_files = self.write_graphs(runs, model_outputs, browser_artifacts)
        result = {
            "summary": summary,
            "files": {
                "evidence_matrix_csv": str(self.output_dir / "evidence_matrix.csv"),
                "evidence_matrix_json": str(self.output_dir / "evidence_matrix.json"),
                "model_outputs_csv": str(self.output_dir / "model_outputs.csv"),
                "model_outputs_json": str(self.output_dir / "model_outputs.json"),
                "browser_artifacts_csv": str(self.output_dir / "browser_artifacts.csv"),
                "browser_artifacts_json": str(self.output_dir / "browser_artifacts.json"),
                **graph_files,
            },
        }
        (self.output_dir / "evidence_analysis.json").write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        return result

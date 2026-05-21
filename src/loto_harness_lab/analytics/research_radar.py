from __future__ import annotations

import csv
import json
from collections import Counter
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import plotly.graph_objects as go


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


@dataclass(frozen=True)
class ResearchItem:
    name: str
    kind: str
    url: str
    category: str
    relevance: int
    maturity: int
    integration_effort: int
    why: str
    recommended_action: str
    evidence_axis: str

    @property
    def priority_score(self) -> float:
        # 高関連・高成熟・低工数を優先する単純スコア。
        return round((self.relevance * 0.48 + self.maturity * 0.32 + (6 - self.integration_effort) * 0.20) * 20, 2)

    def to_dict(self) -> dict[str, Any]:
        data = asdict(self)
        data["priority_score"] = self.priority_score
        return data


DEFAULT_ITEMS: list[ResearchItem] = [
    ResearchItem(
        name="OpenTelemetry GenAI semantic conventions",
        kind="official_spec",
        url="https://opentelemetry.io/docs/specs/semconv/gen-ai/",
        category="telemetry_standard",
        relevance=5,
        maturity=3,
        integration_effort=3,
        why="GenAI span/event/metric namesを標準化し、将来OTLPやPhoenixへ接続しやすくする。",
        recommended_action="TraceEventからOTel GenAI互換フィールドへ写像する。",
        evidence_axis="trace_schema",
    ),
    ResearchItem(
        name="OpenTelemetry GenAI agent spans",
        kind="official_spec",
        url="https://opentelemetry.io/docs/specs/semconv/gen-ai/gen-ai-agent-spans/",
        category="agent_observability",
        relevance=5,
        maturity=3,
        integration_effort=3,
        why="agent/workflow/tool spanの考え方を、ハーネスのrun/step/tool証跡に対応させられる。",
        recommended_action="run_id/task/tool/actionをagent spanとして出力できる準備をする。",
        evidence_axis="agent_trace",
    ),
    ResearchItem(
        name="MLflow GenAI Tracing",
        kind="official_doc",
        url="https://mlflow.org/docs/latest/genai/getting-started/tracing/",
        category="experiment_tracking",
        relevance=4,
        maturity=4,
        integration_effort=3,
        why="prompt/response/intermediate steps/latencyを実験単位で追跡できる。",
        recommended_action="model_evidenceとMLflow runの対応表を追加する。",
        evidence_axis="mlflow",
    ),
    ResearchItem(
        name="Arize Phoenix",
        kind="open_source_tool",
        url="https://arize.com/docs/phoenix/",
        category="llm_observability",
        relevance=4,
        maturity=4,
        integration_effort=4,
        why="OTel/OpenInference対応のOSS観測・評価基盤。外部連携候補として有用。",
        recommended_action="まずはPhoenix互換CSV/JSON exportを追加する。",
        evidence_axis="external_observability",
    ),
    ResearchItem(
        name="Langfuse",
        kind="open_source_tool",
        url="https://langfuse.com/docs",
        category="llm_engineering_platform",
        relevance=4,
        maturity=4,
        integration_effort=4,
        why="tracing, prompt management, evaluation, datasetを統合する代表的OSS。",
        recommended_action="self-host連携より前に、Langfuse風のtrace/prompt/eval列を揃える。",
        evidence_axis="prompt_eval",
    ),
    ResearchItem(
        name="Agentic Harness Engineering paper",
        kind="paper",
        url="https://arxiv.org/abs/2604.25850",
        category="harness_engineering",
        relevance=5,
        maturity=2,
        integration_effort=2,
        why="component/experience/decision observabilityの3柱が、現在のラボ設計と一致する。",
        recommended_action="decision logとedit→outcome検証表を追加する。",
        evidence_axis="decision_observability",
    ),
    ResearchItem(
        name="AI Harness Engineering paper",
        kind="paper",
        url="https://arxiv.org/abs/2605.13357",
        category="harness_architecture",
        relevance=5,
        maturity=2,
        integration_effort=2,
        why="task spec/context/tool/memory/observability/permissions等をハーネス責務として整理。",
        recommended_action="責務ごとのカバレッジマトリクスをWebAppに表示する。",
        evidence_axis="harness_coverage",
    ),
    ResearchItem(
        name="Counterfactual Trace Auditing",
        kind="paper",
        url="https://arxiv.org/abs/2605.11946",
        category="skill_effect_analysis",
        relevance=4,
        maturity=2,
        integration_effort=3,
        why="スキルあり/なしのtraceを比較し、行動変化を測る設計がrepo-effect-studyに近い。",
        recommended_action="contextあり/なし、skillあり/なしのpaired run差分を追加する。",
        evidence_axis="counterfactual_eval",
    ),
    ResearchItem(
        name="ChainForge",
        kind="paper_tool",
        url="https://arxiv.org/abs/2309.09128",
        category="prompt_hypothesis_testing",
        relevance=3,
        maturity=3,
        integration_effort=3,
        why="複数モデル/プロンプト比較と仮説検定UIの先行事例。",
        recommended_action="prompt variants x model matrixをWebAppに追加する。",
        evidence_axis="prompt_matrix",
    ),
]


class ResearchRadar:
    """AIエージェント/ハーネス/観測性の調査結果をアプリ用成果物に変換する。"""

    def __init__(self, reports_dir: str | Path):
        self.reports_dir = Path(reports_dir)
        self.output_dir = self.reports_dir / "research_radar"
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def collect(self) -> list[dict[str, Any]]:
        return [item.to_dict() for item in DEFAULT_ITEMS]

    def recommendations(self, rows: list[dict[str, Any]]) -> list[str]:
        recs: list[str] = []
        by_axis = Counter(str(r.get("evidence_axis")) for r in rows)
        if by_axis:
            recs.append("TraceEventをOTel GenAI/Agent spanへ写像するexportを優先してください。")
            recs.append("skill/contextありなしのcounterfactual runを作り、寄与率とコストを比較してください。")
            recs.append("外部OSS連携より先に、ローカルWebAppでtrace/prompt/eval/artifactの証跡契約を固めてください。")
        return recs

    def write_csv(self, path: Path, rows: list[dict[str, Any]]) -> None:
        if not rows:
            path.write_text("", encoding="utf-8")
            return
        fields: list[str] = []
        for row in rows:
            for key in row:
                if key not in fields:
                    fields.append(key)
        with path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)

    def write_graphs(self, rows: list[dict[str, Any]]) -> dict[str, str]:
        files: dict[str, str] = {}
        priority_path = self.output_dir / "research_priority_graph.html"
        fig = go.Figure()
        fig.add_trace(go.Bar(
            x=[r["name"] for r in rows],
            y=[r["priority_score"] for r in rows],
            text=[r["category"] for r in rows],
            name="priority",
        ))
        fig.update_layout(title="Research / Repository Priority", xaxis_title="source", yaxis_title="priority score")
        fig.write_html(priority_path, include_plotlyjs="cdn")
        files["research_priority_graph_html"] = str(priority_path)

        matrix_path = self.output_dir / "research_matrix_heatmap.html"
        fig2 = go.Figure(data=go.Heatmap(
            z=[[r["relevance"], r["maturity"], r["integration_effort"], r["priority_score"]] for r in rows],
            x=["relevance", "maturity", "integration_effort", "priority_score"],
            y=[r["name"] for r in rows],
            colorscale="Viridis",
        ))
        fig2.update_layout(title="Research matrix")
        fig2.write_html(matrix_path, include_plotlyjs="cdn")
        files["research_matrix_heatmap_html"] = str(matrix_path)

        sankey_path = self.output_dir / "research_to_feature_sankey.html"
        categories = sorted(set(str(r["category"]) for r in rows))
        axes = sorted(set(str(r["evidence_axis"]) for r in rows))
        labels = ["Research"] + categories + axes + ["Loto Harness Lab"]
        idx = {label: i for i, label in enumerate(labels)}
        sources: list[int] = []
        targets: list[int] = []
        values: list[float] = []
        for r in rows:
            sources.append(idx["Research"]); targets.append(idx[str(r["category"])]); values.append(float(r["priority_score"]))
            sources.append(idx[str(r["category"])]); targets.append(idx[str(r["evidence_axis"])]); values.append(float(r["priority_score"]))
            sources.append(idx[str(r["evidence_axis"])]); targets.append(idx["Loto Harness Lab"]); values.append(float(r["priority_score"]))
        fig3 = go.Figure(data=[go.Sankey(node={"label": labels}, link={"source": sources, "target": targets, "value": values})])
        fig3.update_layout(title="Research → Evidence Axis → Lab Feature")
        fig3.write_html(sankey_path, include_plotlyjs="cdn")
        files["research_to_feature_sankey_html"] = str(sankey_path)
        return files

    def generate(self) -> dict[str, Any]:
        rows = self.collect()
        rows = sorted(rows, key=lambda r: r.get("priority_score", 0), reverse=True)
        csv_path = self.output_dir / "research_radar.csv"
        json_path = self.output_dir / "research_radar.json"
        analysis_path = self.output_dir / "research_radar_analysis.json"
        self.write_csv(csv_path, rows)
        json_path.write_text(json.dumps(rows, ensure_ascii=False, indent=2), encoding="utf-8")
        graphs = self.write_graphs(rows)
        summary = {
            "created_at": utc_now(),
            "item_count": len(rows),
            "category_counts": dict(Counter(str(r["category"]) for r in rows)),
            "top_items": rows[:5],
            "recommendations": self.recommendations(rows),
        }
        result = {
            "summary": summary,
            "files": {
                "research_radar_csv": str(csv_path),
                "research_radar_json": str(json_path),
                "analysis_json": str(analysis_path),
                **graphs,
            },
            "rows": rows,
        }
        analysis_path.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
        return result

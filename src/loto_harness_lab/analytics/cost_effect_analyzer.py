from __future__ import annotations

import csv
import json
import math
import statistics
from collections import Counter, defaultdict
from dataclasses import asdict, dataclass
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import plotly.graph_objects as go


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat()


def read_json(path: Path) -> dict[str, Any]:
    try:
        data = json.loads(path.read_text(encoding="utf-8", errors="ignore"))
        return data if isinstance(data, dict) else {}
    except Exception:
        return {}


def safe_float(value: Any) -> float | None:
    try:
        if value is None or value == "":
            return None
        value = float(value)
        if math.isnan(value) or math.isinf(value):
            return None
        return value
    except Exception:
        return None


def word_count(text: str) -> int:
    return len([x for x in text.replace("\n", " ").split(" ") if x.strip()])


def get_path_size_bytes(path: Path) -> int:
    if not path.exists():
        return 0
    if path.is_file():
        return path.stat().st_size
    total = 0
    for item in path.rglob("*"):
        if item.is_file():
            try:
                total += item.stat().st_size
            except OSError:
                pass
    return total


def mann_whitney_u_pvalue(a: list[float], b: list[float]) -> float | None:
    if len(a) < 2 or len(b) < 2:
        return None
    try:
        from scipy.stats import mannwhitneyu

        return float(mannwhitneyu(a, b, alternative="two-sided").pvalue)
    except Exception:
        return None


@dataclass
class ModelCostEffectRow:
    run_id: str
    model: str
    status: str
    context_used: bool
    context_file_count: int
    prompt_chars: int
    response_words: int
    prompt_tokens: int | None
    completion_tokens: int | None
    total_tokens: int | None
    duration_seconds: float | None
    rubric_score: float | None
    evidence_artifact_count: int
    screenshot_count: int
    trace_count: int
    estimated_cost_index: float
    benefit_score: float
    efficiency_score: float
    contribution_rate: float = 0.0
    cost_share: float = 0.0

    def to_dict(self) -> dict[str, Any]:
        return asdict(self)


class CostEffectAnalyzer:
    """モデルごとの効果・寄与率・リソースコスト・傾向を分析する。

    現金コストはローカルOllamaでは直接取得できないため、まずは以下の代理指標を使う。
    - duration_seconds: 実行時間
    - total_tokens: OpenAI互換APIが返す場合のトークン数
    - estimated_cost_index: duration と token を組み合わせた相対コスト指数
    - benefit_score: rubric_score、応答量、証跡量、成功/失敗を統合した相対効果
    """

    def __init__(self, runs_dir: str | Path, reports_dir: str | Path):
        self.runs_dir = Path(runs_dir)
        self.reports_dir = Path(reports_dir)
        self.output_dir = self.reports_dir / "cost_effect"
        self.output_dir.mkdir(parents=True, exist_ok=True)

    def collect(self, limit: int = 200) -> list[ModelCostEffectRow]:
        rows: list[ModelCostEffectRow] = []
        if not self.runs_dir.exists():
            return rows
        run_dirs = sorted([p for p in self.runs_dir.iterdir() if p.is_dir()], key=lambda p: p.name, reverse=True)[:limit]
        for run_dir in run_dirs:
            evidence_path = run_dir / "model_evidence" / "model_evidence.json"
            evidence = read_json(evidence_path)
            if not evidence:
                continue
            prompt_path = run_dir / "model_evidence" / "prompt.md"
            prompt_text = prompt_path.read_text(encoding="utf-8", errors="ignore") if prompt_path.exists() else str(evidence.get("prompt") or "")
            context_files = evidence.get("context_files") or []
            context_used = bool(context_files)
            status = str(evidence.get("status") or "created")
            artifacts = [p for p in run_dir.rglob("*") if p.is_file()]
            screenshot_count = len([p for p in artifacts if p.suffix.lower() == ".png" and "screenshots" in p.parts])
            trace_count = len([p for p in artifacts if p.name == "trace.zip"])
            artifact_count = len(artifacts)
            for result in evidence.get("results", []) or []:
                if not isinstance(result, dict):
                    continue
                model = str(result.get("model") or "unknown")
                response_path = Path(str(result.get("response_path") or ""))
                response_text = response_path.read_text(encoding="utf-8", errors="ignore") if response_path.exists() else str(result.get("content") or "")
                raw = result.get("raw") if isinstance(result.get("raw"), dict) else {}
                usage = raw.get("usage") if isinstance(raw.get("usage"), dict) else {}
                prompt_tokens = safe_int(usage.get("prompt_tokens"))
                completion_tokens = safe_int(usage.get("completion_tokens"))
                total_tokens = safe_int(usage.get("total_tokens"))
                duration = safe_float(result.get("duration_seconds"))
                rubric = safe_float(result.get("rubric_score"))
                resp_words = word_count(response_text)
                estimated_cost = self.estimated_cost(duration, total_tokens, resp_words)
                benefit = self.benefit_score(
                    ok=bool(result.get("ok")),
                    rubric_score=rubric,
                    response_words=resp_words,
                    artifact_count=artifact_count,
                    screenshot_count=screenshot_count,
                    trace_count=trace_count,
                    context_used=context_used,
                )
                efficiency = round(benefit / max(estimated_cost, 0.001), 6)
                rows.append(
                    ModelCostEffectRow(
                        run_id=run_dir.name,
                        model=model,
                        status=status,
                        context_used=context_used,
                        context_file_count=len(context_files),
                        prompt_chars=len(prompt_text),
                        response_words=resp_words,
                        prompt_tokens=prompt_tokens,
                        completion_tokens=completion_tokens,
                        total_tokens=total_tokens,
                        duration_seconds=duration,
                        rubric_score=rubric,
                        evidence_artifact_count=artifact_count,
                        screenshot_count=screenshot_count,
                        trace_count=trace_count,
                        estimated_cost_index=estimated_cost,
                        benefit_score=benefit,
                        efficiency_score=efficiency,
                    )
                )
        total_benefit = sum(r.benefit_score for r in rows) or 1.0
        total_cost = sum(r.estimated_cost_index for r in rows) or 1.0
        for r in rows:
            r.contribution_rate = round(r.benefit_score / total_benefit, 6)
            r.cost_share = round(r.estimated_cost_index / total_cost, 6)
        return rows

    @staticmethod
    def estimated_cost(duration: float | None, total_tokens: int | None, response_words: int) -> float:
        duration_part = max(duration or 0.0, 0.0)
        token_part = (total_tokens or response_words * 1.35 or 0) / 1000.0
        return round(duration_part * 1.0 + token_part * 0.35, 4)

    @staticmethod
    def benefit_score(
        *,
        ok: bool,
        rubric_score: float | None,
        response_words: int,
        artifact_count: int,
        screenshot_count: int,
        trace_count: int,
        context_used: bool,
    ) -> float:
        score = 0.0
        score += 20.0 if ok else 0.0
        if rubric_score is not None:
            score += min(25.0, max(0.0, rubric_score * 25.0))
        score += min(20.0, response_words / 60.0)
        score += min(10.0, artifact_count / 5.0)
        score += min(10.0, screenshot_count * 2.0)
        score += min(10.0, trace_count * 5.0)
        score += 5.0 if context_used else 0.0
        return round(min(score, 100.0), 4)

    def aggregate_by_model(self, rows: list[ModelCostEffectRow]) -> list[dict[str, Any]]:
        grouped: dict[str, list[ModelCostEffectRow]] = defaultdict(list)
        for row in rows:
            grouped[row.model].append(row)
        out: list[dict[str, Any]] = []
        for model, items in sorted(grouped.items()):
            durations = [x.duration_seconds for x in items if x.duration_seconds is not None]
            benefits = [x.benefit_score for x in items]
            costs = [x.estimated_cost_index for x in items]
            out.append(
                {
                    "model": model,
                    "run_count": len(items),
                    "passed_count": sum(1 for x in items if x.status == "passed"),
                    "context_used_count": sum(1 for x in items if x.context_used),
                    "mean_duration_seconds": round(statistics.mean(durations), 4) if durations else None,
                    "mean_benefit_score": round(statistics.mean(benefits), 4) if benefits else None,
                    "mean_cost_index": round(statistics.mean(costs), 4) if costs else None,
                    "mean_efficiency_score": round(statistics.mean([x.efficiency_score for x in items]), 6) if items else None,
                    "total_contribution_rate": round(sum(x.contribution_rate for x in items), 6),
                    "total_cost_share": round(sum(x.cost_share for x in items), 6),
                    "total_tokens": sum(x.total_tokens or 0 for x in items),
                    "total_response_words": sum(x.response_words for x in items),
                }
            )
        return out

    def repo_effect(self, rows: list[ModelCostEffectRow]) -> dict[str, Any]:
        with_context = [r.benefit_score for r in rows if r.context_used]
        without_context = [r.benefit_score for r in rows if not r.context_used]
        duration_with = [r.duration_seconds or 0 for r in rows if r.context_used and r.duration_seconds is not None]
        duration_without = [r.duration_seconds or 0 for r in rows if not r.context_used and r.duration_seconds is not None]
        mean_with = statistics.mean(with_context) if with_context else None
        mean_without = statistics.mean(without_context) if without_context else None
        delta = round((mean_with or 0) - (mean_without or 0), 4) if mean_with is not None and mean_without is not None else None
        relative = round(delta / max(abs(mean_without or 0), 1e-9), 6) if delta is not None else None
        by_model: list[dict[str, Any]] = []
        for model in sorted(set(r.model for r in rows)):
            a = [r.benefit_score for r in rows if r.model == model and r.context_used]
            b = [r.benefit_score for r in rows if r.model == model and not r.context_used]
            by_model.append(
                {
                    "model": model,
                    "with_context_n": len(a),
                    "without_context_n": len(b),
                    "with_context_mean_benefit": round(statistics.mean(a), 4) if a else None,
                    "without_context_mean_benefit": round(statistics.mean(b), 4) if b else None,
                    "benefit_delta": round((statistics.mean(a) if a else 0) - (statistics.mean(b) if b else 0), 4) if a and b else None,
                    "p_value_mannwhitney": mann_whitney_u_pvalue(a, b),
                }
            )
        return {
            "with_context_count": len(with_context),
            "without_context_count": len(without_context),
            "with_context_mean_benefit": round(mean_with, 4) if mean_with is not None else None,
            "without_context_mean_benefit": round(mean_without, 4) if mean_without is not None else None,
            "benefit_delta": delta,
            "relative_benefit_delta": relative,
            "benefit_p_value_mannwhitney": mann_whitney_u_pvalue(with_context, without_context),
            "duration_p_value_mannwhitney": mann_whitney_u_pvalue(duration_with, duration_without),
            "by_model": by_model,
            "interpretation": self.interpret_repo_effect(delta, relative, len(with_context), len(without_context)),
        }

    @staticmethod
    def interpret_repo_effect(delta: float | None, relative: float | None, n_with: int, n_without: int) -> str:
        if n_with == 0 or n_without == 0:
            return "リポジトリ文脈あり/なしの両方の実行が不足しています。repo-effect-study で比較runを作成してください。"
        if delta is None:
            return "効果差を算出できません。"
        if delta > 5:
            return f"リポジトリ文脈により効果スコアが改善している可能性があります。相対差={relative}。"
        if delta < -5:
            return f"リポジトリ文脈が長すぎる、またはノイズ化している可能性があります。相対差={relative}。"
        return f"現時点ではリポジトリ文脈の効果差は小さいです。相対差={relative}。"

    def write_csv(self, path: Path, rows: list[dict[str, Any]]) -> None:
        if not rows:
            path.write_text("", encoding="utf-8")
            return
        fields: list[str] = []
        for row in rows:
            for key in row.keys():
                if key not in fields:
                    fields.append(key)
        with path.open("w", newline="", encoding="utf-8") as f:
            writer = csv.DictWriter(f, fieldnames=fields)
            writer.writeheader()
            writer.writerows(rows)

    def write_graphs(self, rows: list[ModelCostEffectRow], by_model: list[dict[str, Any]]) -> dict[str, str]:
        files: dict[str, str] = {}
        row_dicts = [r.to_dict() for r in rows]
        scatter_path = self.output_dir / "cost_effect_scatter.html"
        fig = go.Figure()
        for model in sorted(set(r.model for r in rows)):
            sub = [r for r in rows if r.model == model]
            fig.add_trace(go.Scatter(
                x=[r.estimated_cost_index for r in sub],
                y=[r.benefit_score for r in sub],
                mode="markers+text",
                text=[r.run_id[-8:] for r in sub],
                name=model,
                hovertext=[f"{r.run_id}<br>{r.model}<br>eff={r.efficiency_score}" for r in sub],
            ))
        fig.update_layout(title="Cost vs Benefit", xaxis_title="estimated cost index", yaxis_title="benefit score")
        fig.write_html(scatter_path, include_plotlyjs="cdn")
        files["cost_effect_scatter_html"] = str(scatter_path)

        contrib_path = self.output_dir / "model_contribution_pie.html"
        if by_model:
            fig2 = go.Figure(data=[go.Pie(labels=[r["model"] for r in by_model], values=[r.get("total_contribution_rate") or 0 for r in by_model], hole=0.35)])
            fig2.update_layout(title="Model contribution rate")
            fig2.write_html(contrib_path, include_plotlyjs="cdn")
            files["model_contribution_pie_html"] = str(contrib_path)

        trend_path = self.output_dir / "model_duration_trend.html"
        fig3 = go.Figure()
        for model in sorted(set(r.model for r in rows)):
            sub = [r for r in rows if r.model == model]
            fig3.add_trace(go.Scatter(x=[r.run_id for r in sub], y=[r.duration_seconds or 0 for r in sub], mode="markers+lines", name=model))
        fig3.update_layout(title="Model duration trend", xaxis_title="run_id", yaxis_title="seconds")
        fig3.write_html(trend_path, include_plotlyjs="cdn")
        files["model_duration_trend_html"] = str(trend_path)

        heatmap_path = self.output_dir / "model_effect_heatmap.html"
        if by_model:
            metrics = ["mean_benefit_score", "mean_cost_index", "mean_efficiency_score", "total_contribution_rate", "total_cost_share"]
            z = [[float(row.get(metric) or 0) for metric in metrics] for row in by_model]
            fig4 = go.Figure(data=go.Heatmap(z=z, x=metrics, y=[row["model"] for row in by_model], colorscale="Viridis"))
            fig4.update_layout(title="Model effect/cost heatmap")
            fig4.write_html(heatmap_path, include_plotlyjs="cdn")
            files["model_effect_heatmap_html"] = str(heatmap_path)

        sankey_path = self.output_dir / "model_cost_benefit_sankey.html"
        labels = ["Repository Context", "No Repository Context"] + [row["model"] for row in by_model] + ["Benefit", "Cost"]
        label_index = {label: i for i, label in enumerate(labels)}
        sources: list[int] = []
        targets: list[int] = []
        values: list[float] = []
        for r in rows:
            src = "Repository Context" if r.context_used else "No Repository Context"
            sources.append(label_index[src]); targets.append(label_index[r.model]); values.append(max(r.benefit_score, 0.1))
            sources.append(label_index[r.model]); targets.append(label_index["Benefit"]); values.append(max(r.benefit_score, 0.1))
            sources.append(label_index[r.model]); targets.append(label_index["Cost"]); values.append(max(r.estimated_cost_index, 0.1))
        fig5 = go.Figure(data=[go.Sankey(node={"label": labels}, link={"source": sources, "target": targets, "value": values})])
        fig5.update_layout(title="Repository context → Model → Benefit/Cost")
        fig5.write_html(sankey_path, include_plotlyjs="cdn")
        files["model_cost_benefit_sankey_html"] = str(sankey_path)
        return files

    def generate(self, limit: int = 200) -> dict[str, Any]:
        rows = self.collect(limit=limit)
        by_model = self.aggregate_by_model(rows)
        repo = self.repo_effect(rows)
        rows_dict = [r.to_dict() for r in rows]
        row_csv = self.output_dir / "model_cost_effect.csv"
        by_model_csv = self.output_dir / "model_contribution.csv"
        repo_json = self.output_dir / "repo_effect_analysis.json"
        analysis_json = self.output_dir / "cost_effect_analysis.json"
        self.write_csv(row_csv, rows_dict)
        self.write_csv(by_model_csv, by_model)
        repo_json.write_text(json.dumps(repo, ensure_ascii=False, indent=2), encoding="utf-8")
        graphs = self.write_graphs(rows, by_model)
        summary = {
            "created_at": utc_now(),
            "row_count": len(rows),
            "model_count": len(set(r.model for r in rows)),
            "context_used_count": sum(1 for r in rows if r.context_used),
            "mean_benefit_score": round(statistics.mean([r.benefit_score for r in rows]), 4) if rows else None,
            "mean_cost_index": round(statistics.mean([r.estimated_cost_index for r in rows]), 4) if rows else None,
            "mean_efficiency_score": round(statistics.mean([r.efficiency_score for r in rows]), 6) if rows else None,
            "status_counts": dict(Counter(r.status for r in rows)),
            "repo_effect": repo,
            "notes": [
                "estimated_cost_index はローカルOllama向けの相対コスト指標です。実電力や金額ではありません。",
                "寄与率は benefit_score の総和に対する割合です。因果効果ではなく、証跡ベースの相対寄与です。",
                "context有無の比較は、同一モデル・類似プロンプトのrunが増えるほど信頼性が上がります。",
            ],
        }
        result = {
            "summary": summary,
            "files": {
                "model_cost_effect_csv": str(row_csv),
                "model_contribution_csv": str(by_model_csv),
                "repo_effect_json": str(repo_json),
                "analysis_json": str(analysis_json),
                **graphs,
            },
            "rows": rows_dict,
            "by_model": by_model,
        }
        analysis_json.write_text(json.dumps(result, ensure_ascii=False, indent=2, default=str), encoding="utf-8")
        return result


def safe_int(value: Any) -> int | None:
    try:
        if value is None or value == "":
            return None
        return int(value)
    except Exception:
        return None

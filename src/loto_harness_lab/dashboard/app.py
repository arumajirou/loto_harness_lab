from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

from loto_harness_lab.analytics.evidence_analyzer import EvidenceAnalyzer
from loto_harness_lab.analytics.cost_effect_analyzer import CostEffectAnalyzer
from loto_harness_lab.analytics.research_radar import ResearchRadar
from loto_harness_lab.analytics.app_audit import AppAuditor
from loto_harness_lab.visualization.agent_visualizer import AgentVisualizer
from loto_harness_lab.config_loader import ConfigLoader
from loto_harness_lab.dashboard.utils import apply_lab_theme, badge, has_columns, show_error
from loto_harness_lab.observability.metrics_collector import MetricsCollector
from loto_harness_lab.observability.realtime_monitor import RealtimeMonitor
from loto_harness_lab.observability.run_index import RunIndex

st.set_page_config(page_title="Loto Harness Lab", layout="wide")
apply_lab_theme()

try:
    loader = ConfigLoader()
    paths = loader.ensure_dirs()
    cfg = loader.load_all()
except Exception as exc:
    show_error("設定の読み込みに失敗しました", exc)
    st.stop()

st.markdown(
    """
<div class="lab-hero">
  <h1 style="margin:0">🔬 Loto Harness Lab</h1>
  <p style="margin:.35rem 0 0 0">研究・運用・予測・分析・可視化・エージェント評価を統合する証跡ラボ</p>
</div>
""",
    unsafe_allow_html=True,
)

with st.sidebar:
    st.header("操作")
    if st.button("メトリクス再集計", use_container_width=True):
        try:
            MetricsCollector(paths.runs_dir, paths.reports_dir).collect(limit=500)
            st.success("再集計しました")
        except Exception as exc:
            show_error("メトリクス再集計に失敗しました", exc)
    if st.button("監視スナップショット取得", use_container_width=True):
        try:
            mon = RealtimeMonitor(paths.lab_dir, paths.target_project, paths.runs_dir, paths.reports_dir, cfg.ollama.base_url)
            mon.write_snapshot(mon.snapshot(scan_target=True))
            st.success("取得しました")
        except Exception as exc:
            show_error("監視スナップショット取得に失敗しました", exc)
    if st.button("証跡Cockpit再分析", use_container_width=True):
        try:
            EvidenceAnalyzer(paths.runs_dir, paths.reports_dir).generate(limit=300)
            st.success("証跡分析を更新しました")
        except Exception as exc:
            show_error("証跡分析に失敗しました", exc)
    if st.button("費用対効果分析", use_container_width=True):
        try:
            CostEffectAnalyzer(paths.runs_dir, paths.reports_dir).generate(limit=300)
            st.success("費用対効果分析を更新しました")
        except Exception as exc:
            show_error("費用対効果分析に失敗しました", exc)
    if st.button("MMD/グラフ再生成", use_container_width=True):
        try:
            AgentVisualizer(paths.runs_dir, paths.reports_dir).generate(limit=100)
            st.success("可視化を更新しました")
        except Exception as exc:
            show_error("可視化に失敗しました", exc)
    if st.button("研究Radar生成", use_container_width=True):
        try:
            ResearchRadar(paths.reports_dir).generate()
            st.success("研究Radarを更新しました")
        except Exception as exc:
            show_error("研究Radarに失敗しました", exc)
    if st.button("App監査", use_container_width=True):
        try:
            AppAuditor(paths.lab_dir, paths.reports_dir).generate()
            st.success("App監査を更新しました")
        except Exception as exc:
            show_error("App監査に失敗しました", exc)
    st.caption("長時間監視や重いモデル実行は Action Center または CLI を使用してください。")

try:
    run_df = RunIndex(paths.runs_dir).to_dataframe(limit=500)
except Exception as exc:
    show_error("Run一覧の読み込みに失敗しました", exc)
    run_df = pd.DataFrame()

summary_path = paths.reports_dir / "observability_summary.json"
try:
    summary = json.loads(summary_path.read_text(encoding="utf-8")) if summary_path.exists() else {}
except Exception as exc:
    show_error("observability_summary.json の読み込みに失敗しました", exc)
    summary = {}

monitor_path = paths.reports_dir / "latest_monitor_snapshot.json"
try:
    monitor = json.loads(monitor_path.read_text(encoding="utf-8")) if monitor_path.exists() else {}
except Exception as exc:
    show_error("latest_monitor_snapshot.json の読み込みに失敗しました", exc)
    monitor = {}

evidence_path = paths.reports_dir / "evidence_cockpit" / "evidence_analysis.json"
try:
    if not evidence_path.exists():
        EvidenceAnalyzer(paths.runs_dir, paths.reports_dir).generate(limit=100)
    evidence = json.loads(evidence_path.read_text(encoding="utf-8")) if evidence_path.exists() else {}
except Exception:
    evidence = {}
evidence_summary = evidence.get("summary", {}) if isinstance(evidence, dict) else {}

cols = st.columns(7)
cols[0].metric("Runs", len(run_df))
cols[1].metric("Failure rate", summary.get("failure_rate", "-"))
cols[2].metric("Evidence score", evidence_summary.get("mean_evidence_score", "-"))
cols[3].metric("Model outputs", evidence_summary.get("model_output_count", 0))
cols[4].metric("Screenshots", evidence_summary.get("screenshot_count", 0))
cols[5].metric("Trace", evidence_summary.get("trace_count", 0))
cols[6].metric("CPU %", monitor.get("cpu_percent", "-"))

recs = evidence_summary.get("recommendations") or []
if recs:
    st.subheader("現在の洞察")
    for rec in recs[:4]:
        kind = "ok" if "良好" in rec else "warn"
        st.markdown(f"{badge('insight', kind)} {rec}", unsafe_allow_html=True)

st.subheader("最新監視スナップショット")
if monitor:
    mcols = st.columns(5)
    mcols[0].metric("Memory %", monitor.get("memory_percent", "-"))
    mcols[1].metric("Disk %", monitor.get("disk_percent", "-"))
    mcols[2].metric("Ollama", "OK" if monitor.get("ollama_api_ok") else "WARN")
    mcols[3].metric("Ollama models", monitor.get("ollama_model_count", "-"))
    gpu = monitor.get("nvidia_gpu") or []
    mcols[4].metric("GPU %", gpu[0].get("gpu_util_percent", "-") if gpu else "-")
else:
    st.info("`loto-harness monitor --samples 1` を実行すると監視データが表示されます。")

left, right = st.columns([1.2, 1])
with left:
    st.subheader("Run一覧")
    if not run_df.empty:
        st.dataframe(run_df, use_container_width=True, hide_index=True)
        if "task" in run_df.columns:
            color = "status" if "status" in run_df.columns else None
            st.plotly_chart(px.histogram(run_df, x="task", color=color, title="Task別Run数"), use_container_width=True)
    else:
        st.info("まだrunがありません。`loto-harness inventory` などを実行してください。")
with right:
    st.subheader("証跡品質")
    q = evidence_summary.get("quality_counts") or {}
    if q:
        qdf = pd.DataFrame([{"quality": k, "count": v} for k, v in q.items()])
        st.plotly_chart(px.pie(qdf, values="count", names="quality", title="Evidence quality distribution"), use_container_width=True)
    else:
        st.info("Evidence Cockpitで証跡分析を生成してください。")

st.subheader("Metrics timeseries")
metrics_csv = paths.reports_dir / "metrics_timeseries.csv"
if metrics_csv.exists():
    try:
        metrics_df = pd.read_csv(metrics_csv)
        st.dataframe(metrics_df.tail(300), use_container_width=True, hide_index=True)
        if has_columns(metrics_df, {"metric", "value", "timestamp"}):
            metric_options = sorted(metrics_df["metric"].dropna().unique())
            if metric_options:
                metric = st.selectbox("metric", metric_options)
                sub = metrics_df[metrics_df["metric"] == metric].copy()
                color = "task" if "task" in sub.columns else None
                st.plotly_chart(px.line(sub, x="timestamp", y="value", color=color, markers=True, title=f"{metric} trend"), use_container_width=True)
        else:
            st.warning("metrics_timeseries.csv に metric/value/timestamp 列がありません。")
    except Exception as exc:
        show_error("Metrics timeseries の表示に失敗しました", exc)
else:
    st.info("`loto-harness collect-metrics` を実行してください。")

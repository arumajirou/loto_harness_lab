from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st
import streamlit.components.v1 as components

from loto_harness_lab.analytics.evidence_analyzer import EvidenceAnalyzer
from loto_harness_lab.config_loader import ConfigLoader
from loto_harness_lab.dashboard.utils import apply_lab_theme, badge, load_json, show_error
from loto_harness_lab.modeling.model_evidence import ModelEvidenceRunner

st.set_page_config(page_title="Evidence Cockpit", layout="wide")
apply_lab_theme()

st.markdown(
    """
<div class="lab-hero">
  <h1 style="margin:0">🧭 Evidence Cockpit / 深層証跡ラボ</h1>
  <p style="margin:.35rem 0 0 0">モデル実行、ブラウザ操作、MMD、HTMLグラフ、監視メトリクスを横断して、作業の根拠・挙動・品質を分析します。</p>
</div>
""",
    unsafe_allow_html=True,
)

try:
    loader = ConfigLoader()
    paths = loader.ensure_dirs()
    cfg = loader.load_all()
except Exception as exc:
    show_error("設定読み込みに失敗しました", exc)
    st.stop()

analyzer = EvidenceAnalyzer(paths.runs_dir, paths.reports_dir)
analysis_path = paths.reports_dir / "evidence_cockpit" / "evidence_analysis.json"

with st.sidebar:
    st.header("操作")
    limit = st.slider("分析対象run数", 10, 300, 100, 10)
    if st.button("証跡を再分析", use_container_width=True):
        try:
            result = analyzer.generate(limit=limit)
            st.success(f"再分析しました: run={result['summary'].get('run_count')}")
            st.rerun()
        except Exception as exc:
            show_error("証跡分析に失敗しました", exc)
    st.divider()
    st.caption("WebAppからOllamaモデルを実行して証跡を生成できます。")
    default_model = st.text_input("model", value="qwen3:latest")
    prompt = st.text_area(
        "prompt",
        value="loto_forecast_project の品質リスク、改善優先度、追加すべきテストを結論から分析してください。",
        height=120,
    )
    context_file = st.text_input("context file", value=str(paths.target_project / "README.md"))
    if st.button("モデル実行して証跡化", type="primary", use_container_width=True):
        try:
            with st.spinner("Ollamaモデル実行中..."):
                result = ModelEvidenceRunner().run(
                    prompt=prompt,
                    models=[m.strip() for m in default_model.split(",") if m.strip()],
                    context_files=[context_file] if context_file else [],
                    visualize=True,
                )
            analyzer.generate(limit=limit)
            st.success(f"model-run 完了: {result.get('run_id')}")
            st.rerun()
        except Exception as exc:
            show_error("モデル実行に失敗しました", exc)

if not analysis_path.exists():
    try:
        analyzer.generate(limit=limit)
    except Exception as exc:
        show_error("初期分析に失敗しました", exc)

analysis = load_json(analysis_path)
summary = analysis.get("summary", {}) if isinstance(analysis, dict) else {}
files = analysis.get("files", {}) if isinstance(analysis, dict) else {}

c1, c2, c3, c4, c5, c6 = st.columns(6)
c1.metric("Runs", summary.get("run_count", 0))
c2.metric("Model outputs", summary.get("model_output_count", 0))
c3.metric("Screenshots", summary.get("screenshot_count", 0))
c4.metric("Trace files", summary.get("trace_count", 0))
c5.metric("Evidence score", summary.get("mean_evidence_score", "-"))
c6.metric("Mean duration", summary.get("mean_duration_seconds", "-"))

recs = summary.get("recommendations") or []
if recs:
    st.subheader("洞察・改善提案")
    for rec in recs:
        kind = "ok" if "良好" in rec else "warn"
        st.markdown(f"{badge('insight', kind)} {rec}", unsafe_allow_html=True)

tab_overview, tab_matrix, tab_models, tab_browser, tab_graphs, tab_raw = st.tabs([
    "Overview",
    "Evidence Matrix",
    "Model Compare",
    "Browser Evidence",
    "Graphs / MMD",
    "Raw Artifacts",
])

with tab_overview:
    left, right = st.columns([1.1, 1])
    with left:
        st.subheader("証跡品質の分布")
        q = summary.get("quality_counts") or {}
        if q:
            qdf = pd.DataFrame([{"quality": k, "count": v} for k, v in q.items()])
            st.plotly_chart(px.pie(qdf, values="count", names="quality", title="Evidence quality"), use_container_width=True)
        else:
            st.info("品質分布データがありません。")
    with right:
        st.subheader("タスク構成")
        t = summary.get("task_counts") or {}
        if t:
            tdf = pd.DataFrame([{"task": k, "count": v} for k, v in t.items()])
            st.plotly_chart(px.bar(tdf, x="task", y="count", title="Task counts"), use_container_width=True)
        else:
            st.info("タスクデータがありません。")

with tab_matrix:
    st.subheader("証跡マトリクス")
    matrix_csv = Path(files.get("evidence_matrix_csv") or paths.reports_dir / "evidence_cockpit" / "evidence_matrix.csv")
    if matrix_csv.exists() and matrix_csv.stat().st_size:
        df = pd.read_csv(matrix_csv)
        quality_filter = st.multiselect("quality", sorted(df.get("quality_level", pd.Series(dtype=str)).dropna().unique()))
        status_filter = st.multiselect("status", sorted(df.get("status", pd.Series(dtype=str)).dropna().unique()))
        view = df.copy()
        if quality_filter and "quality_level" in view.columns:
            view = view[view["quality_level"].isin(quality_filter)]
        if status_filter and "status" in view.columns:
            view = view[view["status"].isin(status_filter)]
        if "quality_level" in view.columns and (view["quality_level"] == "error").any():
            st.error("Internal Server Error / Traceback 等を含む error run があります。赤系の evidence score として扱われます。")
        st.dataframe(view, use_container_width=True, hide_index=True)
        if {"run_id", "evidence_score", "task"}.issubset(view.columns):
            st.plotly_chart(px.bar(view, x="run_id", y="evidence_score", color="task", title="Evidence score by run"), use_container_width=True)
    else:
        st.info("evidence_matrix.csv がありません。")

with tab_models:
    st.subheader("モデル出力の比較")
    model_csv = Path(files.get("model_outputs_csv") or paths.reports_dir / "evidence_cockpit" / "model_outputs.csv")
    if model_csv.exists() and model_csv.stat().st_size:
        mdf = pd.read_csv(model_csv)
        st.dataframe(mdf, use_container_width=True, hide_index=True)
        if "model" in mdf.columns:
            col_a, col_b = st.columns(2)
            with col_a:
                if "duration_seconds" in mdf.columns:
                    st.plotly_chart(px.bar(mdf, x="model", y="duration_seconds", color="ok" if "ok" in mdf.columns else None, title="Model duration"), use_container_width=True)
            with col_b:
                if "word_count" in mdf.columns:
                    st.plotly_chart(px.bar(mdf, x="model", y="word_count", color="run_id" if "run_id" in mdf.columns else None, title="Response word count"), use_container_width=True)
        selected_response = st.selectbox("response", [p for p in mdf.get("response_path", pd.Series(dtype=str)).dropna().tolist() if p])
        if selected_response:
            p = Path(selected_response)
            if p.exists():
                st.markdown(p.read_text(encoding="utf-8", errors="ignore"))
    else:
        st.info("model-run の証跡がありません。サイドバーからモデル実行できます。")

with tab_browser:
    st.subheader("ブラウザ証跡ギャラリー")
    art_csv = Path(files.get("browser_artifacts_csv") or paths.reports_dir / "evidence_cockpit" / "browser_artifacts.csv")
    if art_csv.exists() and art_csv.stat().st_size:
        adf = pd.read_csv(art_csv)
        type_filter = st.multiselect("artifact type", sorted(adf.get("type", pd.Series(dtype=str)).dropna().unique()), default=["screenshot"] if "screenshot" in set(adf.get("type", [])) else None)
        view = adf[adf["type"].isin(type_filter)] if type_filter and "type" in adf.columns else adf
        st.dataframe(view, use_container_width=True, hide_index=True)
        shots = view[view["type"] == "screenshot"] if "type" in view.columns else pd.DataFrame()
        if not shots.empty:
            cols = st.columns(2)
            for i, row in enumerate(shots.head(12).to_dict("records")):
                p = Path(row["path"])
                if p.exists():
                    with cols[i % 2]:
                        st.image(str(p), caption=f"{row.get('run_id')} / {row.get('name')}", use_container_width=True)
    else:
        st.info("browser-record のスクリーンショット証跡がありません。")

with tab_graphs:
    st.subheader("MMD / HTMLグラフ")
    graph_files = [
        ("Evidence Sankey", files.get("evidence_sankey_html")),
        ("Evidence Score", files.get("evidence_score_graph_html")),
        ("Model Compare", files.get("model_comparison_graph_html")),
        ("Evidence Heatmap", files.get("evidence_matrix_heatmap_html")),
    ]
    for title, raw in graph_files:
        if raw and Path(raw).exists():
            with st.expander(title, expanded=title == "Evidence Sankey"):
                components.html(Path(raw).read_text(encoding="utf-8", errors="ignore"), height=560, scrolling=True)
    viz_dir = paths.reports_dir / "visualizations"
    if viz_dir.exists():
        mmd_files = sorted(viz_dir.glob("*.mmd"))
        if mmd_files:
            st.markdown("### Mermaid source")
            for p in mmd_files:
                with st.expander(p.name, expanded=False):
                    st.code(p.read_text(encoding="utf-8", errors="ignore"), language="mermaid")

with tab_raw:
    st.subheader("Raw analysis JSON")
    st.json(analysis)

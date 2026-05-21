from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st
import streamlit.components.v1 as components

from loto_harness_lab.analytics.cost_effect_analyzer import CostEffectAnalyzer
from loto_harness_lab.config_loader import ConfigLoader
from loto_harness_lab.dashboard.utils import apply_lab_theme, show_error, load_json
from loto_harness_lab.modeling.model_evidence import ModelEvidenceRunner

st.set_page_config(page_title="Cost Effect Lab", layout="wide")
apply_lab_theme()

st.markdown(
    """
<div class="lab-hero">
  <h1 style="margin:0">📊 Cost / Effect / Contribution Lab</h1>
  <p style="margin:.35rem 0 0 0">モデルごとのリポジトリ文脈効果、寄与率、リソースコスト、傾向、検定を横断分析します。</p>
</div>
""",
    unsafe_allow_html=True,
)

try:
    loader = ConfigLoader()
    paths = loader.ensure_dirs()
except Exception as exc:
    show_error("設定読み込みに失敗しました", exc)
    st.stop()

analyzer = CostEffectAnalyzer(paths.runs_dir, paths.reports_dir)
analysis_path = paths.reports_dir / "cost_effect" / "cost_effect_analysis.json"

with st.sidebar:
    st.header("操作")
    limit = st.slider("分析対象run数", 10, 500, 200, 10)
    if st.button("費用対効果を再分析", use_container_width=True):
        try:
            result = analyzer.generate(limit=limit)
            st.success(f"分析しました: {result['summary'].get('row_count')} rows")
            st.rerun()
        except Exception as exc:
            show_error("分析に失敗しました", exc)
    st.divider()
    st.caption("リポジトリ文脈あり/なしの比較runをWebAppから作成できます。")
    model_text = st.text_input("models", value="qwen3:latest")
    prompt = st.text_area("prompt", value="loto_forecast_project の品質リスク、改善優先度、必要なテストを結論から分析してください。", height=110)
    context_file = st.text_input("repo context", value=str(paths.target_project / "README.md"))
    max_tokens = st.number_input("max_tokens", min_value=256, max_value=8192, value=1536, step=256)
    if st.button("文脈あり/なし比較を実行", type="primary", use_container_width=True):
        try:
            models = [x.strip() for x in model_text.split(",") if x.strip()]
            runner = ModelEvidenceRunner()
            with st.spinner("baseline no-context run..."):
                runner.run(prompt="[NO_REPOSITORY_CONTEXT]\n" + prompt, models=models, context_files=[], max_tokens=int(max_tokens), visualize=True)
            with st.spinner("repository-context run..."):
                runner.run(prompt="[WITH_REPOSITORY_CONTEXT]\n" + prompt, models=models, context_files=[context_file] if context_file else [], max_tokens=int(max_tokens), visualize=True)
            analyzer.generate(limit=limit)
            st.success("比較runを作成しました")
            st.rerun()
        except Exception as exc:
            show_error("比較runの作成に失敗しました", exc)

if not analysis_path.exists():
    try:
        analyzer.generate(limit=200)
    except Exception as exc:
        show_error("初期分析に失敗しました", exc)

analysis = load_json(analysis_path)
summary = analysis.get("summary", {}) if isinstance(analysis, dict) else {}
files = analysis.get("files", {}) if isinstance(analysis, dict) else {}
repo = summary.get("repo_effect") or {}

c1, c2, c3, c4, c5, c6 = st.columns(6)
c1.metric("Model rows", summary.get("row_count", 0))
c2.metric("Models", summary.get("model_count", 0))
c3.metric("Context used", summary.get("context_used_count", 0))
c4.metric("Benefit", summary.get("mean_benefit_score", "-"))
c5.metric("Cost index", summary.get("mean_cost_index", "-"))
c6.metric("Efficiency", summary.get("mean_efficiency_score", "-"))

st.subheader("リポジトリ文脈効果 / 検定")
rc1, rc2, rc3, rc4 = st.columns(4)
rc1.metric("with context", repo.get("with_context_count", 0))
rc2.metric("without context", repo.get("without_context_count", 0))
rc3.metric("benefit delta", repo.get("benefit_delta", "-"))
rc4.metric("p-value", repo.get("benefit_p_value_mannwhitney", "-"))
st.info(repo.get("interpretation", "repo-effect-study または文脈あり/なし比較runを作成してください。"))

notes = summary.get("notes") or []
if notes:
    with st.expander("指標の読み方", expanded=False):
        for note in notes:
            st.write("- " + str(note))

tab_rows, tab_model, tab_graphs, tab_repo, tab_raw = st.tabs(["Rows", "Model Aggregate", "Graphs", "Repo Effect", "Raw"])

with tab_rows:
    csv_path = Path(files.get("model_cost_effect_csv") or paths.reports_dir / "cost_effect" / "model_cost_effect.csv")
    if csv_path.exists() and csv_path.stat().st_size:
        df = pd.read_csv(csv_path)
        models = sorted(df.get("model", pd.Series(dtype=str)).dropna().unique())
        selected = st.multiselect("model filter", models, default=models[:5] if models else [])
        view = df[df["model"].isin(selected)] if selected and "model" in df.columns else df
        st.dataframe(view, use_container_width=True, hide_index=True)
        if {"estimated_cost_index", "benefit_score", "model"}.issubset(view.columns):
            st.plotly_chart(px.scatter(view, x="estimated_cost_index", y="benefit_score", color="model", size="response_words" if "response_words" in view.columns else None, hover_data=["run_id", "efficiency_score"], title="Cost vs Benefit"), use_container_width=True)
    else:
        st.info("model_cost_effect.csv がありません。")

with tab_model:
    agg_path = Path(files.get("model_contribution_csv") or paths.reports_dir / "cost_effect" / "model_contribution.csv")
    if agg_path.exists() and agg_path.stat().st_size:
        adf = pd.read_csv(agg_path)
        st.dataframe(adf, use_container_width=True, hide_index=True)
        if "model" in adf.columns:
            if "total_contribution_rate" in adf.columns:
                st.plotly_chart(px.bar(adf, x="model", y="total_contribution_rate", title="Model contribution rate"), use_container_width=True)
            if {"mean_efficiency_score", "mean_cost_index"}.issubset(adf.columns):
                st.plotly_chart(px.scatter(adf, x="mean_cost_index", y="mean_efficiency_score", size="run_count", color="model", title="Efficiency vs Cost"), use_container_width=True)
    else:
        st.info("model_contribution.csv がありません。")

with tab_graphs:
    for title, key in [
        ("Cost Effect Scatter", "cost_effect_scatter_html"),
        ("Contribution Pie", "model_contribution_pie_html"),
        ("Duration Trend", "model_duration_trend_html"),
        ("Effect Heatmap", "model_effect_heatmap_html"),
        ("Cost Benefit Sankey", "model_cost_benefit_sankey_html"),
    ]:
        raw = files.get(key)
        if raw and Path(raw).exists():
            with st.expander(title, expanded=title == "Cost Benefit Sankey"):
                components.html(Path(raw).read_text(encoding="utf-8", errors="ignore"), height=620, scrolling=True)

with tab_repo:
    st.json(repo)
    by_model = repo.get("by_model") or []
    if by_model:
        rdf = pd.DataFrame(by_model)
        st.dataframe(rdf, use_container_width=True, hide_index=True)
        if {"model", "benefit_delta"}.issubset(rdf.columns):
            st.plotly_chart(px.bar(rdf, x="model", y="benefit_delta", title="Repo context benefit delta by model"), use_container_width=True)

with tab_raw:
    st.json(analysis)

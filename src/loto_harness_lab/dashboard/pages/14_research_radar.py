from __future__ import annotations

from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st
import streamlit.components.v1 as components

from loto_harness_lab.analytics.research_radar import ResearchRadar
from loto_harness_lab.dashboard.utils import apply_lab_theme, get_paths, load_json, show_error

st.set_page_config(page_title="Research Radar", layout="wide")
apply_lab_theme()
st.markdown(
    """
<div class="lab-hero">
  <h1 style="margin:0">🛰️ Research Radar / ハーネス研究・リポジトリ調査</h1>
  <p style="margin:.35rem 0 0 0">AIエージェント観測性、ハーネスエンジニアリング、LLM評価、プロンプト/コンテキスト実験の先行事例を機能化するための優先度表です。</p>
</div>
""",
    unsafe_allow_html=True,
)
try:
    paths = get_paths()
except Exception as exc:
    show_error("設定読み込みに失敗しました", exc)
    st.stop()

analyzer = ResearchRadar(paths.reports_dir)
analysis_path = paths.reports_dir / "research_radar" / "research_radar_analysis.json"
if st.button("研究Radarを再生成", type="primary"):
    try:
        analyzer.generate()
        st.success("更新しました")
        st.rerun()
    except Exception as exc:
        show_error("研究Radar生成に失敗しました", exc)
if not analysis_path.exists():
    try:
        analyzer.generate()
    except Exception as exc:
        show_error("初期生成に失敗しました", exc)

analysis = load_json(analysis_path)
summary = analysis.get("summary", {}) if isinstance(analysis, dict) else {}
files = analysis.get("files", {}) if isinstance(analysis, dict) else {}
rows = analysis.get("rows", []) if isinstance(analysis, dict) else []

cols = st.columns(4)
cols[0].metric("Items", summary.get("item_count", 0))
cols[1].metric("Categories", len(summary.get("category_counts", {}) or {}))
cols[2].metric("Top priority", round(rows[0].get("priority_score", 0), 2) if rows else "-")
cols[3].metric("Evidence axes", len(set(r.get("evidence_axis") for r in rows)) if rows else 0)

recs = summary.get("recommendations") or []
if recs:
    st.subheader("実装への示唆")
    for rec in recs:
        st.write("- " + str(rec))

if rows:
    df = pd.DataFrame(rows)
    st.subheader("調査マトリクス")
    st.dataframe(df, use_container_width=True, hide_index=True)
    if {"priority_score", "category", "name"}.issubset(df.columns):
        st.plotly_chart(px.bar(df, x="name", y="priority_score", color="category", title="Research priority"), use_container_width=True)
    if {"relevance", "maturity", "integration_effort", "category"}.issubset(df.columns):
        st.plotly_chart(px.scatter(df, x="integration_effort", y="relevance", size="maturity", color="category", hover_name="name", title="Relevance vs integration effort"), use_container_width=True)
else:
    st.info("研究Radarデータがありません。")

st.subheader("HTML可視化")
for key in ["research_priority_graph_html", "research_matrix_heatmap_html", "research_to_feature_sankey_html"]:
    path = Path(files.get(key) or "")
    if path.exists():
        with st.expander(path.name, expanded=key.endswith("priority_graph_html")):
            components.html(path.read_text(encoding="utf-8", errors="ignore"), height=520, scrolling=True)

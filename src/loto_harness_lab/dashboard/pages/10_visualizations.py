from __future__ import annotations

from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

from loto_harness_lab.config_loader import ConfigLoader
from loto_harness_lab.dashboard.utils import apply_lab_theme, show_error
from loto_harness_lab.visualization.agent_visualizer import AgentVisualizer

st.set_page_config(page_title="Visualizations", layout="wide")
apply_lab_theme()

st.markdown(
    """
<div class="lab-hero">
  <h1 style="margin:0">📈 Visualizations / MMD / Sequence</h1>
  <p style="margin:.35rem 0 0 0">エージェント挙動、モデル実行、ブラウザ証跡を Mermaid と Plotly で可視化します。</p>
</div>
""",
    unsafe_allow_html=True,
)

paths = ConfigLoader().ensure_dirs()
viz_dir = paths.reports_dir / "visualizations"

with st.sidebar:
    st.header("操作")
    limit = st.slider("対象run数", 10, 300, 100, 10)
    compile_mmd = st.checkbox("MMDをSVGにコンパイル", value=True)
    if st.button("可視化を再生成", type="primary", use_container_width=True):
        try:
            result = AgentVisualizer(paths.runs_dir, paths.reports_dir).generate(limit=limit, compile_mmd=compile_mmd, output_format="svg")
            st.success("可視化を生成しました")
            st.json(result.get("summary", {}))
            st.rerun()
        except Exception as exc:
            show_error("可視化生成に失敗しました", exc)

if not viz_dir.exists():
    st.info("まだ可視化ファイルがありません。`loto-harness visualize-agent --compile` を実行してください。")
    st.stop()

mmd_files = sorted(viz_dir.glob("*.mmd"))
svg_files = sorted(viz_dir.glob("*.svg"))
html_files = sorted(viz_dir.glob("*.html"))
json_files = sorted(viz_dir.glob("*.json"))

c1, c2, c3, c4 = st.columns(4)
c1.metric("MMD", len(mmd_files))
c2.metric("SVG", len(svg_files))
c3.metric("HTML", len(html_files))
c4.metric("JSON", len(json_files))

tab_svg, tab_html, tab_mmd, tab_summary = st.tabs(["Compiled SVG", "Interactive HTML", "Mermaid Source", "Summary"])

with tab_svg:
    st.subheader("コンパイル済みSVG")
    if svg_files:
        for path in svg_files:
            with st.expander(path.name, expanded="sequence" in path.name):
                try:
                    components.html(path.read_text(encoding="utf-8", errors="ignore"), height=640, scrolling=True)
                except Exception as exc:
                    show_error(f"{path.name} の表示に失敗しました", exc)
                st.caption(str(path))
    else:
        st.info("SVGがありません。`loto-harness visualize-agent --compile --output-format svg` を実行してください。")

with tab_html:
    st.subheader("HTMLグラフ / Mermaid HTML")
    if html_files:
        selected = st.selectbox("HTML file", [p.name for p in html_files])
        path = next(p for p in html_files if p.name == selected)
        components.html(path.read_text(encoding="utf-8", errors="ignore"), height=720, scrolling=True)
        st.caption(str(path))
    else:
        st.info("HTMLグラフがありません。")

with tab_mmd:
    st.subheader("Mermaid MMDソース")
    for path in mmd_files:
        with st.expander(path.name, expanded="sequence" in path.name):
            st.code(path.read_text(encoding="utf-8", errors="ignore"), language="mermaid")

with tab_summary:
    summary = viz_dir / "agent_visualization_summary.json"
    if summary.exists():
        st.json(summary.read_text(encoding="utf-8", errors="ignore"))
    else:
        st.info("summary JSONがありません。")

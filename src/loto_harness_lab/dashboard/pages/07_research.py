from __future__ import annotations

import pandas as pd
import streamlit as st

from loto_harness_lab.analytics.research_radar import ResearchRadar
from loto_harness_lab.dashboard.utils import apply_lab_theme, get_paths, load_json, show_error

st.set_page_config(page_title="Research", layout="wide")
apply_lab_theme()
st.title("🔎 Research / 調査・考察")
try:
    paths = get_paths()
except Exception as exc:
    show_error("設定読み込みに失敗しました", exc)
    st.stop()

if st.button("研究Radarを生成", type="primary"):
    ResearchRadar(paths.reports_dir).generate()
    st.success("生成しました")
    st.rerun()
analysis = load_json(paths.reports_dir / "research_radar" / "research_radar_analysis.json")
if not analysis:
    st.info("研究Radarが未生成です。上のボタンを押してください。")
else:
    st.json(analysis.get("summary", {}))
    rows = analysis.get("rows", [])
    if rows:
        st.dataframe(pd.DataFrame(rows), use_container_width=True, hide_index=True)

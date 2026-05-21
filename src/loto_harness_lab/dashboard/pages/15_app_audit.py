from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st
import streamlit.components.v1 as components

from loto_harness_lab.analytics.app_audit import AppAuditor
from loto_harness_lab.dashboard.utils import apply_lab_theme, get_paths, load_json, show_error

st.set_page_config(page_title="App Audit", layout="wide")
apply_lab_theme()
st.markdown(
    """
<div class="lab-hero">
  <h1 style="margin:0">🧪 App Audit / 空タブ・UI品質監査</h1>
  <p style="margin:.35rem 0 0 0">何も表示されないページ、プレースホルダー、ボタン不足、グラフ不足を静的に検出します。</p>
</div>
""",
    unsafe_allow_html=True,
)
try:
    paths = get_paths()
except Exception as exc:
    show_error("設定読み込みに失敗しました", exc)
    st.stop()

auditor = AppAuditor(paths.lab_dir, paths.reports_dir)
analysis_path = paths.reports_dir / "app_audit" / "app_audit_analysis.json"
if st.button("App監査を再生成", type="primary"):
    try:
        auditor.generate()
        st.success("更新しました")
        st.rerun()
    except Exception as exc:
        show_error("App監査に失敗しました", exc)
if not analysis_path.exists():
    try:
        auditor.generate()
    except Exception as exc:
        show_error("初期監査に失敗しました", exc)
analysis = load_json(analysis_path)
summary = analysis.get("summary", {}) if isinstance(analysis, dict) else {}
files = analysis.get("files", {}) if isinstance(analysis, dict) else {}
rows = analysis.get("rows", []) if isinstance(analysis, dict) else []

cols = st.columns(4)
cols[0].metric("Pages", summary.get("page_count", 0))
cols[1].metric("High risk", len(summary.get("high_risk_pages", []) or []))
cols[2].metric("Status types", len(summary.get("status_counts", {}) or {}))
cols[3].metric("Recommendations", len(summary.get("recommendations", []) or []))

if summary.get("recommendations"):
    st.subheader("改善提案")
    for rec in summary.get("recommendations", []):
        st.write("- " + str(rec))

if rows:
    df = pd.DataFrame(rows)
    st.dataframe(df, use_container_width=True, hide_index=True)
else:
    st.info("監査データがありません。")

st.subheader("監査グラフ")
for key in ["page_status_html", "page_feature_matrix_html"]:
    path = Path(files.get(key) or "")
    if path.exists():
        with st.expander(path.name, expanded=True):
            components.html(path.read_text(encoding="utf-8", errors="ignore"), height=500, scrolling=True)

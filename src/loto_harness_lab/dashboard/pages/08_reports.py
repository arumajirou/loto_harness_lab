from __future__ import annotations

from pathlib import Path

import streamlit as st
import streamlit.components.v1 as components

from loto_harness_lab.dashboard.action_runner import run_action
from loto_harness_lab.dashboard.utils import apply_lab_theme, get_paths, show_error

st.set_page_config(page_title="Reports", layout="wide")
apply_lab_theme()
st.title("📄 Reports / レポート")
try:
    paths = get_paths()
except Exception as exc:
    show_error("設定読み込みに失敗しました", exc)
    st.stop()

cols = st.columns(4)
commands = [
    ("監視レポート", ["observability-report"]),
    ("証跡分析", ["evidence-analyze", "--limit", "100"]),
    ("費用対効果", ["cost-effect-analyze", "--limit", "200"]),
    ("アップロードZIP", ["pack-upload", "--all-runs", "--limit", "20", "--output-dir", "/mnt/e/env/fc/zips"]),
    ("正常画面だけでZIP", ["pack-upload", "--all-runs", "--limit", "20", "--output-dir", "/mnt/e/env/fc/zips", "--exclude-failed-browser"]),
]
for i, (label, args) in enumerate(commands):
    if cols[i].button(label, use_container_width=True):
        st.session_state["reports_last"] = run_action(args, cwd=paths.lab_dir, timeout_seconds=300)
if st.session_state.get("reports_last"):
    st.code(st.session_state["reports_last"].get("stdout") or st.session_state["reports_last"].get("stderr") or "")

st.subheader("HTML/Markdownレポート")
files = sorted(list(paths.reports_dir.rglob("*.html")) + list(paths.reports_dir.rglob("*.md")), key=lambda p: p.stat().st_mtime if p.exists() else 0, reverse=True)
if not files:
    st.info("レポートがありません。上のボタンで生成してください。")
else:
    selected = st.selectbox("report", files, format_func=lambda p: str(p.relative_to(paths.lab_dir)))
    if selected.suffix.lower() == ".html":
        components.html(selected.read_text(encoding="utf-8", errors="ignore"), height=650, scrolling=True)
    else:
        st.markdown(selected.read_text(encoding="utf-8", errors="ignore"))

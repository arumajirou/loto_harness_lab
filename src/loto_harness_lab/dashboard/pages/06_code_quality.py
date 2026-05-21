from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from loto_harness_lab.dashboard.utils import load_run_index, show_error

st.title("Code Quality / 品質ゲート")
try:
    df = load_run_index(limit=1000)
    checks = df[df["task"].astype(str).str.contains("run_checks", na=False)] if not df.empty and "task" in df.columns else pd.DataFrame()
    if checks.empty:
        st.info("品質ゲートrunがありません。")
        st.stop()

    st.dataframe(checks, use_container_width=True)
    if "pass_rate" in checks.columns and "created_at" in checks.columns:
        color = "task" if "task" in checks.columns else None
        st.plotly_chart(px.line(checks, x="created_at", y="pass_rate", color=color, markers=True, title="Pass rate trend"), use_container_width=True)
    if "total_duration_seconds" in checks.columns:
        color = "status" if "status" in checks.columns else None
        st.plotly_chart(px.bar(checks, x="run_id", y="total_duration_seconds", color=color, title="Check duration"), use_container_width=True)
except Exception as exc:
    show_error("Code Qualityページでエラーが発生しました", exc)

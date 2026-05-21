from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from loto_harness_lab.dashboard.utils import get_paths, load_run_index, show_error

st.title("Runs / 実行履歴")
try:
    paths = get_paths()
    df = load_run_index(limit=1000)
    if df.empty:
        st.info("runがありません。")
        st.stop()

    st.dataframe(df, use_container_width=True)
    cols = st.columns(4)
    cols[0].metric("runs", len(df))
    cols[1].metric("failed", int((df.get("status") == "failed").sum()) if "status" in df.columns else 0)
    cols[2].metric("reports", int(df.get("report_exists", pd.Series(dtype=bool)).fillna(False).sum()) if "report_exists" in df.columns else 0)
    cols[3].metric("artifacts", int(pd.to_numeric(df.get("artifact_count"), errors="coerce").fillna(0).sum()) if "artifact_count" in df.columns else 0)

    if "task" in df.columns:
        color = "status" if "status" in df.columns else None
        st.plotly_chart(px.histogram(df, x="task", color=color, title="Task x Status"), use_container_width=True)
    if "total_duration_seconds" in df.columns:
        sub = df.dropna(subset=["total_duration_seconds"]).head(100)
        if not sub.empty:
            color = "task" if "task" in sub.columns else None
            st.plotly_chart(px.bar(sub, x="run_id", y="total_duration_seconds", color=color, title="Duration by run"), use_container_width=True)

    run_ids = df["run_id"].dropna().astype(str).tolist() if "run_id" in df.columns else []
    if run_ids:
        selected = st.selectbox("Reportを表示", run_ids)
        report = paths.runs_dir / selected / "report.md"
        if report.exists():
            st.markdown(report.read_text(encoding="utf-8"))
        else:
            st.warning("report.md がありません。")
except Exception as exc:
    show_error("Runsページでエラーが発生しました", exc)

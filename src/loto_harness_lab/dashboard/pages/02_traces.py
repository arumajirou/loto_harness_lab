from __future__ import annotations

import plotly.express as px
import streamlit as st

from loto_harness_lab.analysis.trace_analyzer import analyze_traces, trace_dataframe
from loto_harness_lab.dashboard.utils import get_paths, show_error

st.title("Traces / トレース")
try:
    paths = get_paths()
    summary = analyze_traces(paths.logs_dir, paths.runs_dir)
    st.json(summary)

    df = trace_dataframe(paths.logs_dir)
    if df.empty:
        st.info("trace JSONL がありません。")
        st.stop()

    st.dataframe(df.tail(500), use_container_width=True)
    if "event_type" in df.columns:
        color = "level" if "level" in df.columns else None
        st.plotly_chart(px.histogram(df, x="event_type", color=color, title="Event type counts"), use_container_width=True)
    if "run_id" in df.columns:
        color = "level" if "level" in df.columns else None
        st.plotly_chart(px.histogram(df, x="run_id", color=color, title="Run event counts"), use_container_width=True)
except Exception as exc:
    show_error("Tracesページでエラーが発生しました", exc)

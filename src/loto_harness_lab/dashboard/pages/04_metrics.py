from __future__ import annotations

import plotly.express as px
import streamlit as st

from loto_harness_lab.dashboard.utils import load_metrics_df, show_error

st.title("Metrics / メトリクス")
try:
    df = load_metrics_df()
    if df.empty:
        st.info("`loto-harness collect-metrics` を実行してください。")
        st.stop()
    st.dataframe(df, use_container_width=True)
    required = {"metric", "value", "timestamp"}
    if not required.issubset(set(df.columns)):
        st.warning("metrics_timeseries.csv に metric/value/timestamp 列がありません。")
        st.stop()
    options = sorted(df["metric"].dropna().unique())
    if not options:
        st.info("metric 値がありません。")
        st.stop()
    metric = st.selectbox("metric", options)
    sub = df[df["metric"] == metric].copy()
    color = "task" if "task" in sub.columns else None
    st.plotly_chart(px.line(sub, x="timestamp", y="value", color=color, markers=True, title=f"{metric} trend"), use_container_width=True)
    x = "task" if "task" in sub.columns else None
    st.plotly_chart(px.box(sub, x=x, y="value", points="all", title=f"{metric} distribution"), use_container_width=True)
except Exception as exc:
    show_error("Metricsページでエラーが発生しました", exc)

from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from loto_harness_lab.dashboard.utils import apply_lab_theme, get_paths, load_run_index, show_error

st.set_page_config(page_title="Forecast Accuracy", layout="wide")
apply_lab_theme()
st.title("📈 Forecast Accuracy / 予測精度")
try:
    paths = get_paths()
    df = load_run_index(limit=1000)
except Exception as exc:
    show_error("読み込みに失敗しました", exc)
    st.stop()

forecast_runs = df[df.get("task", pd.Series(dtype=str)).astype(str).str.contains("forecast", na=False)] if not df.empty and "task" in df.columns else pd.DataFrame()
if forecast_runs.empty:
    st.info("予測精度runがありません。CSVを指定して analyze-forecast を実行してください。")
    st.code("loto-harness analyze-forecast --csv-path /path/to/predictions.csv --actual-col y --pred-col yhat", language="bash")
else:
    st.dataframe(forecast_runs, use_container_width=True, hide_index=True)
    numeric_cols = [c for c in forecast_runs.columns if c.lower() in {"mae", "rmse", "smape", "primary_value"}]
    for col in numeric_cols:
        st.plotly_chart(px.bar(forecast_runs, x="run_id", y=col, color="status" if "status" in forecast_runs.columns else None, title=col), use_container_width=True)

st.subheader("精度レポート探索")
reports = list(paths.runs_dir.glob("*/forecast_metrics.json"))
if reports:
    selected = st.selectbox("forecast_metrics.json", reports, format_func=lambda p: p.parent.name)
    st.json(pd.read_json(selected).to_dict() if selected.exists() else {})
else:
    st.warning("forecast_metrics.json はまだありません。")

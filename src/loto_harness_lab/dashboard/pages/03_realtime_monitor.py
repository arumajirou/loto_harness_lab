from __future__ import annotations

import plotly.express as px
import streamlit as st

from loto_harness_lab.dashboard.utils import get_paths, load_json, load_monitor_df, show_error

st.title("Realtime Monitor / リアルタイム監視")
try:
    paths = get_paths()
    latest = load_json(paths.reports_dir / "latest_monitor_snapshot.json")
    if latest:
        cols = st.columns(5)
        cols[0].metric("CPU %", latest.get("cpu_percent", "-"))
        cols[1].metric("Memory %", latest.get("memory_percent", "-"))
        cols[2].metric("Disk %", latest.get("disk_percent", "-"))
        cols[3].metric("Runs", latest.get("run_count", "-"))
        cols[4].metric("Ollama", "OK" if latest.get("ollama_api_ok") else "WARN")
        st.json(latest)
    else:
        st.info("`loto-harness monitor --samples 1` を実行してください。")

    df = load_monitor_df()
    if not df.empty:
        st.dataframe(df.tail(500), use_container_width=True)
        for metric in ["cpu_percent", "memory_percent", "disk_percent", "memory_available_gb"]:
            if metric in df.columns and "timestamp" in df.columns:
                st.plotly_chart(px.line(df, x="timestamp", y=metric, markers=True, title=metric), use_container_width=True)
    else:
        st.info("realtime_metrics.jsonl はまだありません。")
except Exception as exc:
    show_error("Realtime Monitorページでエラーが発生しました", exc)

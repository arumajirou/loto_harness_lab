from __future__ import annotations

import pandas as pd
import plotly.express as px
import streamlit as st

from loto_harness_lab.dashboard.action_runner import run_action
from loto_harness_lab.dashboard.utils import apply_lab_theme, get_paths, load_json, show_error

st.set_page_config(page_title="Models", layout="wide")
apply_lab_theme()
st.title("🤖 Models / モデル実行・比較")
try:
    paths = get_paths()
except Exception as exc:
    show_error("設定読み込みに失敗しました", exc)
    st.stop()

with st.expander("WebAppからモデル実行", expanded=True):
    model = st.text_input("model", value="qwen3:latest")
    prompt = st.text_area("prompt", value="loto_forecast_project の品質リスク、改善優先度、追加テストを結論から分析してください。", height=100)
    context = st.text_input("context file", value=str(paths.target_project / "README.md"))
    if st.button("model-runを実行", type="primary"):
        args = ["model-run", "--model", model, "--prompt", prompt, "--visualize"]
        if context:
            args += ["--context-files", context]
        with st.spinner("モデル実行中..."):
            st.session_state["models_last"] = run_action(args, cwd=paths.lab_dir, timeout_seconds=900)
    if st.session_state.get("models_last"):
        res = st.session_state["models_last"]
        st.success("成功") if res.get("ok") else st.error("失敗")
        st.code(res.get("stdout") or res.get("stderr") or "")

cost = load_json(paths.reports_dir / "cost_effect" / "cost_effect_analysis.json")
rows = cost.get("rows", []) if isinstance(cost, dict) else []
if rows:
    df = pd.DataFrame(rows)
    st.subheader("モデル実行履歴")
    st.dataframe(df, use_container_width=True, hide_index=True)
    if {"model", "benefit_score", "estimated_cost_index"}.issubset(df.columns):
        st.plotly_chart(px.scatter(df, x="estimated_cost_index", y="benefit_score", color="model", hover_data=["run_id"], title="Cost vs Benefit"), use_container_width=True)
else:
    st.info("モデル証跡がありません。上のボタンで model-run を実行してください。")

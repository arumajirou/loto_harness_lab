from __future__ import annotations

import pandas as pd
import streamlit as st

from loto_harness_lab.context.context_builder import ContextBuilder
from loto_harness_lab.dashboard.action_runner import run_action
from loto_harness_lab.dashboard.utils import apply_lab_theme, get_paths, load_json, show_error

st.set_page_config(page_title="Prompt Context Lab", layout="wide")
apply_lab_theme()
st.title("🧠 Prompt / Context Lab")
try:
    paths = get_paths()
except Exception as exc:
    show_error("設定読み込みに失敗しました", exc)
    st.stop()

prompt = st.text_area("prompt", value="このリポジトリの改善優先度を結論から分析してください。", height=100)
files_text = st.text_area("context files / 1行1ファイル", value=str(paths.target_project / "README.md"), height=90)
files = [x.strip() for x in files_text.splitlines() if x.strip()]
cols = st.columns(2)
if cols[0].button("コンテキストを構築", type="primary"):
    try:
        bundle = ContextBuilder(paths.target_project).build(prompt, files)
        st.session_state["context_bundle"] = bundle.to_dict()
    except Exception as exc:
        show_error("コンテキスト構築に失敗しました", exc)
if cols[1].button("このコンテキストでmodel-run"):
    args = ["model-run", "--model", "qwen3:latest", "--prompt", prompt, "--visualize"]
    for f in files:
        args += ["--context-files", f]
    st.session_state["context_model_run"] = run_action(args, cwd=paths.lab_dir, timeout_seconds=900)

if st.session_state.get("context_bundle"):
    st.subheader("Context bundle")
    st.json(st.session_state["context_bundle"])
if st.session_state.get("context_model_run"):
    st.subheader("model-run result")
    st.code(st.session_state["context_model_run"].get("stdout") or st.session_state["context_model_run"].get("stderr") or "")

analysis = load_json(paths.reports_dir / "cost_effect" / "cost_effect_analysis.json")
rows = analysis.get("rows", []) if isinstance(analysis, dict) else []
if rows:
    df = pd.DataFrame(rows)
    if "context_used" in df.columns:
        st.subheader("文脈使用状況")
        st.dataframe(df[[c for c in ["run_id", "model", "context_used", "context_file_count", "benefit_score", "estimated_cost_index"] if c in df.columns]], use_container_width=True, hide_index=True)
else:
    st.info("文脈あり/なし比較は Cost / Effect Lab または repo-effect-study で作成できます。")

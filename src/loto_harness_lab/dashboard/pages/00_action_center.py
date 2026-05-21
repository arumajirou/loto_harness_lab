from __future__ import annotations

import json
from pathlib import Path

import streamlit as st

from loto_harness_lab.dashboard.action_runner import grouped_actions, maybe_json, run_action
from loto_harness_lab.dashboard.utils import apply_lab_theme, get_paths, show_error

st.set_page_config(page_title="Action Center", layout="wide")
apply_lab_theme()

st.markdown(
    """
<div class="lab-hero">
  <h1 style="margin:0">🎛️ Action Center / 全機能ボタン操作</h1>
  <p style="margin:.35rem 0 0 0">CLIで実行していた診断・監視・証跡生成・分析・可視化・エクスポートをWebApp内のボタンから実行します。</p>
</div>
""",
    unsafe_allow_html=True,
)

try:
    paths = get_paths()
except Exception as exc:
    show_error("設定読み込みに失敗しました", exc)
    st.stop()

with st.sidebar:
    st.header("一括操作")
    compile_diagrams = st.checkbox("MermaidもSVGコンパイル", value=False)
    if st.button("研究ラボを一括更新", type="primary", use_container_width=True):
        args = ["lab-refresh", "--limit", "100"]
        if compile_diagrams:
            args.append("--compile-diagrams")
        with st.spinner("主要分析を一括更新中..."):
            st.session_state["last_action_result"] = run_action(args, cwd=paths.lab_dir, timeout_seconds=600)
    if st.button("アップロードZIP作成", use_container_width=True):
        st.session_state["last_action_result"] = run_action(["pack-upload", "--all-runs", "--limit", "20", "--output-dir", "/mnt/e/env/fc/zips"], cwd=paths.lab_dir, timeout_seconds=300)
    if st.button("正常画面だけでZIP作成", use_container_width=True):
        st.session_state["last_action_result"] = run_action(["pack-upload", "--all-runs", "--limit", "20", "--output-dir", "/mnt/e/env/fc/zips", "--exclude-failed-browser"], cwd=paths.lab_dir, timeout_seconds=300)
    st.caption("長時間のモデル実行は途中で止めず、完了後にページを再読込してください。")

st.subheader("クイックモデル実行")
with st.form("quick_model_run"):
    model = st.text_input("model", value="qwen3:latest")
    prompt = st.text_area("prompt", value="loto_forecast_project の品質リスク、改善優先度、追加すべきテスト、ハーネス改善点を結論から分析してください。", height=110)
    context_file = st.text_input("context file", value=str(paths.target_project / "README.md"))
    submitted = st.form_submit_button("モデル実行 → 証跡化 → 可視化", type="primary")
if submitted:
    args = ["model-run", "--model", model, "--prompt", prompt, "--visualize"]
    if context_file:
        args += ["--context-files", context_file]
    with st.spinner("Ollamaモデル実行中..."):
        st.session_state["last_action_result"] = run_action(args, cwd=paths.lab_dir, timeout_seconds=900)

st.subheader("機能ボタン一覧")
groups = grouped_actions()
for group, actions in groups.items():
    with st.expander(group, expanded=group in {"診断", "証跡生成", "分析"}):
        cols = st.columns(3)
        for idx, action in enumerate(actions):
            with cols[idx % 3]:
                st.markdown(f"**{action.label}**")
                st.caption(action.description)
                if st.button(action.label, key=f"action_{action.key}", use_container_width=True):
                    with st.spinner(f"実行中: {action.label}"):
                        st.session_state["last_action_result"] = run_action(action.command, cwd=paths.lab_dir, timeout_seconds=action.timeout_seconds)

st.subheader("最後の実行結果")
result = st.session_state.get("last_action_result")
if result:
    ok = bool(result.get("ok"))
    st.success("成功") if ok else st.error("失敗")
    st.code(str(result.get("command", "")), language="bash")
    stdout = str(result.get("stdout") or "")
    stderr = str(result.get("stderr") or "")
    parsed = maybe_json(stdout)
    if parsed is not None:
        st.json(parsed)
    if stdout:
        with st.expander("stdout", expanded=parsed is None):
            st.code(stdout)
    if stderr:
        with st.expander("stderr", expanded=not ok):
            st.code(stderr)
else:
    st.info("左または各カテゴリのボタンを押すと、ここに実行結果が表示されます。")

st.subheader("主要成果物")
files = [
    paths.reports_dir / "observability_report.html",
    paths.reports_dir / "evidence_cockpit" / "evidence_analysis.json",
    paths.reports_dir / "cost_effect" / "cost_effect_analysis.json",
    paths.reports_dir / "visualizations" / "agent_sequence.svg",
    paths.reports_dir / "research_radar" / "research_radar_analysis.json",
    paths.reports_dir / "app_audit" / "app_audit_analysis.json",
]
for path in files:
    if path.exists():
        st.markdown(f"- ✅ `{path}`")
    else:
        st.markdown(f"- ⏳ `{path}`")

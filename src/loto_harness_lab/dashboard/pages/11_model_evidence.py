from __future__ import annotations

from pathlib import Path

import pandas as pd
import streamlit as st

from loto_harness_lab.config_loader import ConfigLoader
from loto_harness_lab.dashboard.utils import load_json

st.set_page_config(page_title="Model Evidence", layout="wide")
st.title("🤖 Model Execution Evidence / 作業証跡")
st.caption("loto-harness model-run で実行したOllamaモデルの入力・出力・証跡・可視化を表示します。")

paths = ConfigLoader().ensure_dirs()
runs_dir = paths.runs_dir

st.code("loto-harness model-run --model qwen3:latest --prompt '分析してください' --visualize", language="bash")

run_dirs = sorted([p for p in runs_dir.iterdir() if p.is_dir()], key=lambda p: p.name, reverse=True) if runs_dir.exists() else []
model_runs = []
for rd in run_dirs:
    ev = rd / "model_evidence" / "model_evidence.json"
    if ev.exists():
        model_runs.append((rd.name, ev, load_json(ev)))

if not model_runs:
    st.info("まだ model-run の証跡がありません。CLIで `loto-harness model-run` を実行してください。")
    st.stop()

selected = st.selectbox("run_id", [r[0] for r in model_runs])
run_id, evidence_path, evidence = next(r for r in model_runs if r[0] == selected)
summary = evidence.get("summary", {})

c1, c2, c3, c4 = st.columns(4)
c1.metric("models", summary.get("model_count", 0))
c2.metric("ok", summary.get("ok_count", 0))
c3.metric("failed", summary.get("failed_count", 0))
c4.metric("duration", summary.get("total_duration_seconds", "-"))

st.subheader("Prompt")
with st.expander("入力プロンプト / Context", expanded=False):
    prompt_md = evidence_path.parent / "prompt.md"
    st.code(prompt_md.read_text(encoding="utf-8", errors="ignore") if prompt_md.exists() else evidence.get("prompt", ""), language="markdown")

st.subheader("Model outputs")
for result in evidence.get("results", []) or []:
    model = result.get("model", "model")
    with st.expander(f"{model} / ok={result.get('ok')} / {result.get('duration_seconds')}s", expanded=False):
        response_path = Path(result.get("response_path") or "")
        if response_path.exists():
            st.markdown(response_path.read_text(encoding="utf-8", errors="ignore"))
        else:
            st.write(result.get("content") or result.get("error"))
        st.json({k: v for k, v in result.items() if k not in {"raw", "content"}})

st.subheader("Evidence events")
events = evidence.get("events", []) or []
if events:
    st.dataframe(pd.DataFrame(events), use_container_width=True)
else:
    st.info("events がありません。")

st.subheader("Visual artifacts")
for path in sorted(evidence_path.parent.glob("*.mmd")):
    with st.expander(path.name, expanded=False):
        st.code(path.read_text(encoding="utf-8"), language="mermaid")

html_files = sorted(evidence_path.parent.glob("*.html"))
if html_files:
    for path in html_files:
        st.markdown(f"- `{path.name}` — `{path}`")
else:
    st.info("HTMLグラフはありません。`--visualize` を付けて実行してください。")

st.subheader("Raw evidence JSON")
with st.expander("model_evidence.json", expanded=False):
    st.json(evidence)

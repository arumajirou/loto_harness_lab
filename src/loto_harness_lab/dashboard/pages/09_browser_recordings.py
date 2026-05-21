from __future__ import annotations

import json
from pathlib import Path

import pandas as pd
import streamlit as st

from loto_harness_lab.config_loader import ConfigLoader
from loto_harness_lab.dashboard.utils import show_error

st.set_page_config(page_title="Browser Recordings", layout="wide")
st.title("🖥️ Browser Recordings / スクリーンショット記録")
st.caption("Playwrightで取得したスクリーンショット、HTMLスナップショット、trace.zipを確認します。")

try:
    paths = ConfigLoader().ensure_dirs()
except Exception as exc:
    show_error("設定読み込みに失敗しました", exc)
    st.stop()

runs = []
try:
    for p in sorted(paths.runs_dir.glob("*/app_screen_capture.json"), reverse=True):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            data["record_file"] = str(p)
            runs.append(data)
        except Exception:
            pass
    for p in sorted(paths.runs_dir.glob("*/browser_recording.json"), reverse=True):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            data["record_file"] = str(p)
            runs.append(data)
        except Exception:
            pass
    for p in sorted(paths.runs_dir.glob("*/browser_screenshots.json"), reverse=True):
        try:
            data = json.loads(p.read_text(encoding="utf-8"))
            for item in data.get("results", []):
                item["record_file"] = str(p)
                runs.append(item)
        except Exception:
            pass
except Exception as exc:
    show_error("ブラウザ記録の探索に失敗しました", exc)

if not runs:
    st.info("まだブラウザ記録がありません。`loto-harness browser-screenshot --url http://localhost:8521` などを実行してください。")
    st.code("loto-harness browser-diagnose\nloto-harness browser-screenshot --url http://localhost:8521", language="bash")
    st.stop()

rows = []
for item in runs:
    rows.append({
        "run_id": item.get("run_id", ""),
        "ok": item.get("ok", ""),
        "url": item.get("url", ""),
        "screenshots": len(item.get("screenshots", []) or []),
        "duration_seconds": item.get("duration_seconds", ""),
        "output_dir": item.get("output_dir", ""),
        "trace_zip_path": item.get("trace_zip_path", ""),
        "error": item.get("error", ""),
    })

df = pd.DataFrame(rows)
st.dataframe(df, use_container_width=True)

selected = st.selectbox("record", list(range(len(runs))), format_func=lambda i: f"{rows[i]['run_id']} | {rows[i]['url']} | screenshots={rows[i]['screenshots']}")
item = runs[selected]

st.subheader("Manifest")
st.json(item)

st.subheader("Screenshots")
shots = item.get("screenshots", []) or []
if shots:
    for shot in shots:
        sp = Path(shot)
        if sp.exists():
            st.image(str(sp), caption=str(sp), use_container_width=True)
        else:
            st.warning(f"見つかりません: {shot}")
else:
    st.info("スクリーンショットはありません。")

if item.get("trace_zip_path"):
    tp = Path(item["trace_zip_path"])
    if tp.exists():
        st.subheader("Playwright trace")
        st.write(str(tp))
        st.caption("CLIで確認: `uv run playwright show-trace <trace.zip>`")

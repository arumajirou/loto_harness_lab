from __future__ import annotations

import json
import traceback
from pathlib import Path
from typing import Any, Callable

import pandas as pd
import streamlit as st

from loto_harness_lab.config_loader import ConfigLoader
from loto_harness_lab.observability.run_index import RunIndex


def get_paths():
    return ConfigLoader().ensure_dirs()


def load_run_index(limit: int | None = None) -> pd.DataFrame:
    try:
        paths = get_paths()
        return RunIndex(paths.runs_dir).to_dataframe(limit=limit)
    except Exception as exc:
        show_error("run index の読み込みに失敗しました", exc)
        return pd.DataFrame()


def load_json(path: str | Path) -> dict[str, Any]:
    p = Path(path)
    if not p.exists():
        return {}
    try:
        return json.loads(p.read_text(encoding="utf-8"))
    except Exception as exc:
        show_error(f"JSONの読み込みに失敗しました: {p}", exc)
        return {}


def load_metrics_df() -> pd.DataFrame:
    try:
        paths = get_paths()
        csv_path = paths.reports_dir / "metrics_timeseries.csv"
        if csv_path.exists():
            return pd.read_csv(csv_path)
    except Exception as exc:
        show_error("metrics_timeseries.csv の読み込みに失敗しました", exc)
    return pd.DataFrame()


def load_monitor_df() -> pd.DataFrame:
    try:
        paths = get_paths()
        path = paths.reports_dir / "realtime_metrics.jsonl"
        if not path.exists():
            return pd.DataFrame()
        rows = []
        for line in path.read_text(encoding="utf-8", errors="ignore").splitlines():
            try:
                rows.append(json.loads(line))
            except Exception:
                pass
        return pd.DataFrame(rows)
    except Exception as exc:
        show_error("realtime_metrics.jsonl の読み込みに失敗しました", exc)
        return pd.DataFrame()


def show_error(title: str, exc: BaseException) -> None:
    st.error(title)
    with st.expander("詳細エラー", expanded=False):
        st.code("".join(traceback.format_exception(type(exc), exc, exc.__traceback__)))


def safe_section(title: str, fn: Callable[[], Any]) -> Any:
    try:
        return fn()
    except Exception as exc:
        show_error(title, exc)
        return None


def has_columns(df: pd.DataFrame, columns: set[str]) -> bool:
    return not df.empty and columns.issubset(set(df.columns))


def apply_lab_theme() -> None:
    """Streamlit標準UIにカード風の余白・視認性を追加する。"""
    st.markdown(
        """
<style>
.block-container {padding-top: 1.4rem; padding-bottom: 2rem; max-width: 1500px;}
[data-testid="stMetricValue"] {font-size: 1.8rem;}
.lab-hero {padding: 1.1rem 1.2rem; border-radius: 1rem; background: linear-gradient(135deg, rgba(60,90,255,.12), rgba(0,180,150,.10)); border: 1px solid rgba(120,120,120,.25); margin-bottom: 1rem;}
.lab-card {padding: 1rem; border-radius: 1rem; border: 1px solid rgba(120,120,120,.25); background: rgba(255,255,255,.03); box-shadow: 0 1px 10px rgba(0,0,0,.05);}
.small-muted {font-size: .86rem; opacity: .72;}
.evidence-good {color: #00a36c; font-weight: 700;}
.evidence-warn {color: #cc8500; font-weight: 700;}
.evidence-bad {color: #cc3333; font-weight: 700;}
</style>
""",
        unsafe_allow_html=True,
    )


def badge(text: str, kind: str = "info") -> str:
    color = {"ok": "#0a7f4f", "warn": "#a36300", "bad": "#a33", "info": "#4060aa"}.get(kind, "#4060aa")
    return f"<span style='display:inline-block;padding:.15rem .5rem;border-radius:999px;background:{color}22;color:{color};border:1px solid {color}66;font-size:.8rem'>{text}</span>"

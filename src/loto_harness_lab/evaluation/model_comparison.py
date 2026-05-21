from __future__ import annotations

import pandas as pd


def compare_models(rows: list[dict]) -> pd.DataFrame:
    df = pd.DataFrame(rows)
    if df.empty:
        return df
    sort_cols = [c for c in ["ok", "duration_seconds", "rubric_score"] if c in df.columns]
    return df.sort_values(sort_cols, ascending=[False, True, False][: len(sort_cols)]) if sort_cols else df

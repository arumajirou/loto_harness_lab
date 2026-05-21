from __future__ import annotations

import pandas as pd


def rolling_summary(df: pd.DataFrame, value_col: str, window: int = 7) -> pd.DataFrame:
    out = df.copy()
    out[f"{value_col}_rolling_mean"] = out[value_col].rolling(window=window, min_periods=1).mean()
    out[f"{value_col}_rolling_std"] = out[value_col].rolling(window=window, min_periods=2).std()
    return out

from __future__ import annotations

import numpy as np
import pandas as pd


def forecast_metrics(df: pd.DataFrame, actual_col: str, pred_col: str) -> dict[str, float]:
    y = df[actual_col].astype(float).to_numpy()
    p = df[pred_col].astype(float).to_numpy()
    err = p - y
    mae = float(np.mean(np.abs(err)))
    rmse = float(np.sqrt(np.mean(err**2)))
    denom = (np.abs(y) + np.abs(p)) / 2
    smape = float(np.mean(np.where(denom == 0, 0, np.abs(err) / denom)) * 100)
    return {"mae": round(mae, 6), "rmse": round(rmse, 6), "smape": round(smape, 6)}

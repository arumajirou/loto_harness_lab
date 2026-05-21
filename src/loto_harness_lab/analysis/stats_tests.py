from __future__ import annotations

import numpy as np
from scipy import stats


def paired_ttest(a: list[float], b: list[float]) -> dict:
    stat, p = stats.ttest_rel(np.asarray(a, dtype=float), np.asarray(b, dtype=float), nan_policy="omit")
    return {"test": "paired_ttest", "statistic": float(stat), "p_value": float(p)}


def wilcoxon_test(a: list[float], b: list[float]) -> dict:
    stat, p = stats.wilcoxon(np.asarray(a, dtype=float), np.asarray(b, dtype=float))
    return {"test": "wilcoxon", "statistic": float(stat), "p_value": float(p)}

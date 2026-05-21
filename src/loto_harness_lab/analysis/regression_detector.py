from __future__ import annotations


def detect_metric_regression(previous: float, current: float, tolerance: float = 0.05, lower_is_better: bool = True) -> dict:
    if lower_is_better:
        regressed = current > previous * (1 + tolerance)
    else:
        regressed = current < previous * (1 - tolerance)
    return {"previous": previous, "current": current, "tolerance": tolerance, "regressed": regressed}

import pandas as pd
from loto_harness_lab.evaluation.forecast_accuracy_grader import forecast_metrics


def test_forecast_metrics():
    df = pd.DataFrame({"y": [1, 2, 3], "yhat": [1, 2, 4]})
    m = forecast_metrics(df, "y", "yhat")
    assert m["mae"] > 0
    assert "smape" in m

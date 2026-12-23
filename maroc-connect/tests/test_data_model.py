import numpy as np
import pytest

from maroc_connect.data import validate_series
from maroc_connect.model import features, predict_next
from maroc_connect.training import backtest, quality_gate


@pytest.mark.parametrize("mutation", ["duplicate", "gap", "nan", "negative", "order"])
def test_rejects_invalid_history(series, mutation):
    if mutation == "duplicate":
        series.loc[4, "quarter"] = series.loc[3, "quarter"]
    elif mutation == "gap":
        series = series.drop(5)
    elif mutation == "order":
        series = series.iloc[::-1]
    else:
        series.loc[5, "subscriptions"] = np.nan if mutation == "nan" else -1
    with pytest.raises(ValueError):
        validate_series(series)


def test_future_values_cannot_change_earlier_forecasts(series):
    before, rows = backtest(series, "ridge_100", 40, 48)
    series.loc[48:, "subscriptions"] *= 100
    after, later_rows = backtest(series, "ridge_100", 40, 48)
    assert before == after
    assert rows == later_rows
    assert all(r["last_training_quarter"] < r["quarter"] for r in rows)


def test_constant_growth_is_recovered_by_seasonal_reference(series):
    series["subscriptions"] = 1000000 + np.arange(len(series)) * 10000
    assert predict_next(series, 1, "seasonal") == series.subscriptions.iloc[-1] + 10000


def test_feature_contract():
    assert features([100, 110, 125, 140, 160], 1).tolist()[:6] == [160, 20, 15, 15, 10, 15]


def test_quality_rejects_degradation_and_nonfinite():
    limits = {"max_mase": 1, "min_gain_vs_naive": .05, "max_regression_vs_champion": .02}
    baseline = {"mae": 100}
    assert not quality_gate({"mae": 120, "mase": 1.2}, baseline, limits)["passed"]
    assert not quality_gate({"mae": 50, "mase": .5}, baseline, limits, {"mae": 20})["passed"]
    assert not quality_gate({"mae": float("nan"), "mase": .5}, baseline, limits)["passed"]
    assert quality_gate({"mae": 50, "mase": .5}, baseline, limits)["passed"]

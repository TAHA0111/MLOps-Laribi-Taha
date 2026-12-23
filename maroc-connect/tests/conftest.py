import numpy as np
import pandas as pd
import pytest


@pytest.fixture
def series():
    periods = pd.period_range("2006Q1", periods=64, freq="Q")
    return pd.DataFrame({"quarter": periods.astype(str),
                         "subscriptions": 1_000_000 + np.arange(64) * 20_000 + np.sin(np.arange(64)) * 5000})


@pytest.fixture
def bundle(series):
    return {"schema_version": 1, "version": "test-version", "kind": "naive", "estimator": None,
            "history": series.to_dict(orient="records"), "last_quarter": series.quarter.iloc[-1],
            "validation_abs_errors": [1000, 2000, 3000], "source_sha256": "a" * 64,
            "trained_at": "2026-12-07T00:00:00Z", "metrics": {"mae": 2000, "mase": .1}}

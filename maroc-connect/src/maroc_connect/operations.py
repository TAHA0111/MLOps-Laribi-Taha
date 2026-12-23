from __future__ import annotations

import numpy as np

from maroc_connect.common import ROOT, config, utcnow, write_json
from maroc_connect.data import load_series
from maroc_connect.model import predict_next
from maroc_connect.serving import load_bundle


def replay(root=ROOT):
    """Démonstration sur la validation, en laissant le test terminal hors de cette simulation."""
    frame = load_series(root)
    p = config(root)
    end = len(frame) - p["training"]["holdout_quarters"]
    start = end - p["training"]["validation_quarters"]
    rows = []
    # Politique fixée pour la démonstration, pas d'optimisation sur le test final.
    for i in range(start, end):
        value = predict_next(frame.iloc[:i], int(frame.quarter.iloc[i][-1]), "ridge_100")
        rows.append({"trained_through": frame.quarter.iloc[i - 1], "forecast_quarter": frame.quarter.iloc[i],
                     "prediction": value, "revealed_actual": float(frame.subscriptions.iloc[i]),
                     "absolute_error": abs(float(frame.subscriptions.iloc[i]) - value)})
    report = {"kind": "ridge_100", "steps": rows, "excluded_holdout_start": frame.quarter.iloc[end],
              "note": "Simulation chronologique avec le fichier révisé courant, sans dates de publication historiques."}
    write_json(root / "reports/replay.json", report)
    return report


def monitor(root=ROOT):
    """Les performances réelles ne sont évaluables que lorsque la cible a été publiée."""
    frame = load_series(root)
    bundle = load_bundle(root)
    trained = np.array([r["subscriptions"] for r in bundle["history"]])
    current = frame.subscriptions.to_numpy()
    common = min(len(trained), len(current))
    revised = bool(not np.allclose(trained[:common], current[:common], rtol=0, atol=.01))
    period = __import__("pandas").Period(frame.quarter.iloc[-1], freq="Q").end_time
    age_days = (__import__("pandas").Timestamp.now(tz="UTC").tz_localize(None) - period).days
    from maroc_connect.serving import forecast
    pending = forecast(bundle)
    published = frame.loc[frame.quarter == pending["quarter"], "subscriptions"]
    outcome = None if published.empty else {"quarter": pending["quarter"], "prediction": pending["subscriptions"],
        "actual": float(published.iloc[0]), "absolute_error": abs(float(published.iloc[0]) - pending["subscriptions"])}
    result = {"checked_at": utcnow(), "model_version": bundle["version"], "forecast_outcome": outcome,
              "latest_quarter": frame.quarter.iloc[-1], "model_as_of": bundle["last_quarter"],
              "new_labels": max(0, len(frame) - len(trained)), "historical_revision": revised,
              "days_since_quarter_end": age_days, "stale_source": age_days > 180,
              "action": "review_and_retrain" if revised or len(frame) > len(trained) else "no_new_label"}
    write_json(root / "reports/monitoring.json", result)
    return result

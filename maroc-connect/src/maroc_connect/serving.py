from __future__ import annotations

from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from maroc_connect.common import ROOT, digest, read_json
from maroc_connect.model import features, predict_next


def load_bundle(root: Path = ROOT) -> dict:
    release = read_json(root / "models/current.json")
    path = (root / release["path"]).resolve()
    if not path.is_relative_to((root / "models").resolve()):
        raise ValueError("Chemin d'artefact interdit.")
    if digest(path) != release["sha256"]:
        raise ValueError("Empreinte de l'artefact invalide.")
    # Les fichiers joblib proviennent exclusivement de notre pipeline de confiance.
    bundle = joblib.load(path)
    if bundle.get("schema_version") != 1:
        raise ValueError("Version du contrat d'artefact inconnue.")
    return bundle


def forecast(bundle: dict) -> dict:
    history = pd.DataFrame(bundle["history"])
    next_period = pd.Period(bundle["last_quarter"], freq="Q") + 1
    if bundle["estimator"] is None:
        value = predict_next(history, next_period.quarter, bundle["kind"])
    else:
        X = features(history.subscriptions, next_period.quarter).reshape(1, -1)
        value = float(bundle["estimator"].predict(X)[0])
    if not np.isfinite(value) or value < 0:
        raise ValueError("Prévision invalide.")
    radius = float(np.quantile(bundle["validation_abs_errors"], .8))
    return {"quarter": str(next_period), "subscriptions": round(value),
            "lower": round(max(0, value - radius)), "upper": round(value + radius),
            "interval_note": "Bande indicative fondée sur les erreurs de validation ; couverture future non garantie.",
            "as_of": bundle["last_quarter"], "model_version": bundle["version"], "model_kind": bundle["kind"],
            "unit": "abonnements", "source_sha256": bundle["source_sha256"]}

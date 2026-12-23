"""Explicabilité du meilleur candidat appris, sans le promouvoir ni consulter le test terminal."""
import numpy as np
from interpret.glassbox import ExplainableBoostingRegressor
from sklearn.inspection import permutation_importance

from maroc_connect.common import ROOT, config, read_json, write_json
from maroc_connect.data import load_series
from maroc_connect.explain import explain
from maroc_connect.model import FEATURES, GrowthForecaster, supervised

selection = read_json(ROOT / "reports/selection.json")
learned = {k: v for k, v in selection["validation"].items() if k not in {"naive", "seasonal", "drift"}}
kind = min(learned, key=lambda k: learned[k]["mae"])
frame = load_series()
p = config()["training"]
end = len(frame) - p["holdout_quarters"]
start = end - p["validation_quarters"]
history = frame.iloc[:start]
X, y = supervised(history)
model = GrowthForecaster(kind).fit(X, y)
bundle = {"version": "validation-only-explanation", "kind": kind, "estimator": model,
    "history": history.to_dict(orient="records"), "last_quarter": history.quarter.iloc[-1],
    "validation_abs_errors": [abs(o["error"]) for o in learned[kind]["observations"]],
    "source_sha256": selection["source_sha256"]}
report = explain(ROOT, bundle, "explain-candidate")

X_all, y_all = supervised(frame.iloc[:end])
X_val, y_val = X_all[-p["validation_quarters"]:], y_all[-p["validation_quarters"]:]
importance = permutation_importance(model, X_val, y_val, scoring="neg_mean_absolute_error", n_repeats=5, random_state=42)

report["permutation_mae_increase"] = dict(zip(FEATURES, importance.importances_mean.tolist(), strict=True))

ebm = ExplainableBoostingRegressor(interactions=0, max_bins=16, outer_bags=4, max_rounds=1000, random_state=42, n_jobs=1)
ebm.fit(X, y - X[:, 0])
report["ebm_validation_mae_fixed_origin"] = float(np.abs(y_val - (X_val[:, 0] + ebm.predict(X_val))).mean())
report["ebm_monotonic_constraints"] = "Aucune contrainte imposée : aucune relation monotone métier justifiée dans ces variables historiques."
report["status"] = "Candidat pédagogique, non promu ; aucune métrique du test terminal utilisée."
write_json(ROOT / "reports/explain-candidate/explanations.json", report)
print(f"Candidat expliqué : {kind}. Rapports dans reports/explain-candidate.")

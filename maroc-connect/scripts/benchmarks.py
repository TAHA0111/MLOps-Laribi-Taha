"""Comparaisons pédagogiques hors promotion : FLAML / H2O sur la validation uniquement."""
import argparse
import os
from pathlib import Path

import numpy as np

from maroc_connect.common import ROOT, config, write_json
from maroc_connect.data import load_series
from maroc_connect.model import FEATURES, supervised

os.environ.setdefault("MLFLOW_DISABLE_AGENT_HINT", "1")
parser = argparse.ArgumentParser()
parser.add_argument("engine", choices=["flaml", "h2o"])
args = parser.parse_args()
p = config()
frame = load_series()
end = len(frame) - p["training"]["holdout_quarters"]
start = end - p["training"]["validation_quarters"]
X, y = supervised(frame.iloc[:start])
X_all, y_all = supervised(frame.iloc[:end])
X_val, y_val = X_all[-p["training"]["validation_quarters"]:], y_all[-p["training"]["validation_quarters"]:]
target = y - X[:, 0]
target_val = y_val - X_val[:, 0]
if args.engine == "flaml":
    from flaml import AutoML
    model = AutoML()
    model.fit(X_train=X, y_train=target, X_val=X_val, y_val=target_val, task="regression",
              metric="mae", eval_method="holdout", estimator_list=["rf", "extra_tree", "lgbm"],
              max_iter=12, time_budget=60, seed=42, n_jobs=1, verbose=0,
              log_file_name=str(ROOT / "reports/flaml-search.jsonl"))
    prediction = np.maximum(0, X_val[:, 0] + model.predict(X_val))
    extra = {"best_estimator": model.best_estimator, "best_config": model.best_config}
else:
    import h2o
    from h2o.automl import H2OAutoML
    h2o.init(ip="127.0.0.1", port=55001, nthreads=2, max_mem_size="1G", bind_to_localhost=True)
    train = h2o.H2OFrame(np.column_stack([X, target]), column_names=[*FEATURES, "growth"])
    val = h2o.H2OFrame(np.column_stack([X_val, target_val]), column_names=[*FEATURES, "growth"])
    model = H2OAutoML(max_models=5, seed=42, nfolds=0, sort_metric="MAE",
                      include_algos=["GLM", "GBM", "DRF"], verbosity="warn")
    model.train(x=FEATURES, y="growth", training_frame=train, validation_frame=val, leaderboard_frame=val)
    prediction = np.maximum(0, X_val[:, 0] + model.leader.predict(val).as_data_frame().iloc[:, 0].to_numpy())
    output = ROOT / "models/benchmarks/h2o"
    output.mkdir(parents=True, exist_ok=True)
    binary_path = h2o.save_model(model.leader, path=str(output), force=True)
    model.leaderboard.as_data_frame().to_csv(ROOT / "reports/h2o-leaderboard.csv", index=False)
    extra = {"best_estimator": model.leader.model_id, "binary_model": str(Path(binary_path).relative_to(ROOT)),
             "export_note": "Binaire H2O lié à la version du moteur ; MOJO non disponible dans la variante OSS 3.46.0.12."}
report = {"engine": args.engine, "mae": float(np.mean(np.abs(y_val - prediction))),
          "validation_start": frame.quarter.iloc[start], "validation_end": frame.quarter.iloc[end - 1],
          "protocol": "Origine fixe : entraînement avant la validation, variables mises à jour à chaque observation ; comparaison distincte du backtest expanding-window principal.",
          "holdout_used": False, "promotion": "manual_review_required", **extra}
write_json(ROOT / f"reports/benchmark-{args.engine}.json", report)
print(report)
if args.engine == "h2o":
    h2o.cluster().shutdown(prompt=False)

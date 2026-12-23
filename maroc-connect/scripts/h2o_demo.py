"""Ouvre H2O Flow avec le modèle déjà entraîné, sans nouvelle recherche AutoML."""
import json
import math
import time
from pathlib import Path

import h2o
import pandas as pd

from maroc_connect.common import utcnow, write_json

ROOT = Path(__file__).resolve().parents[1]
report = json.loads((ROOT / "reports/benchmark-h2o.json").read_text(encoding="utf-8"))
if h2o.__version__ != "3.46.0.12":
    raise RuntimeError("Le modèle binaire de démonstration exige H2O 3.46.0.12.")
h2o.init(ip="127.0.0.1", port=55001, nthreads=2, max_mem_size="512M", bind_to_localhost=True)
model = h2o.load_model(str(ROOT / report["binary_model"]))
validation = pd.read_csv(ROOT / "workflows/lowcode/validation.csv")
frame = h2o.H2OFrame(validation, destination_frame="maroc_connect_validation")
predictions = model.predict(frame)
predictions.set_names(["growth_prediction"])
prediction = predictions.as_data_frame().iloc[:, 0]
mae = float((prediction - validation["growth"]).abs().mean())
if not math.isclose(mae, report["mae"], rel_tol=1e-6):
    raise RuntimeError("Le modèle H2O rechargé ne reproduit pas le benchmark enregistré.")
write_json(ROOT / "reports/h2o-demo-status.json", {
    "checked_at": utcnow(), "url": "http://127.0.0.1:55001/", "model_loaded": model.model_id,
    "validation_rows": len(validation), "mae": mae, "matches_saved_benchmark": True,
    "holdout_used": False, "new_training": False,
})
print("H2O Flow prêt : http://127.0.0.1:55001/ ; modèle et validation rechargés.", flush=True)
try:
    while True:
        time.sleep(30)
except KeyboardInterrupt:
    pass

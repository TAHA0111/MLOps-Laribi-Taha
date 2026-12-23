"""Vérifie les sorties du moteur KNIME et documente le benchmark, sans promotion."""
import csv
import hashlib
import json
import math
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
WORKFLOW = ROOT / "workflows/knime/MarocConnect"
NS = {"k": "http://www.knime.org/2008/09/XMLConfig"}


def rows(path):
    with path.open(encoding="utf-8", newline="") as stream:
        return list(csv.DictReader(stream))


def sha(path):
    return hashlib.sha256(path.read_bytes()).hexdigest()


def validate():
    split = json.loads((ROOT / "workflows/lowcode/split.json").read_text())
    fingerprints = {}
    for part, expected in [("train", split["train_rows"]), ("validation", split["validation_rows"])]:
        embedded = WORKFLOW / f"data/{part}.csv"
        original = ROOT / f"workflows/lowcode/{part}.csv"
        if sha(embedded) != sha(original) or len(rows(embedded)) != expected:
            raise ValueError(f"Export {part} différent du découpage commun.")
        fingerprints[part] = sha(embedded)
    states = {}
    for settings in WORKFLOW.glob("*/settings.xml"):
        root = ET.parse(settings).getroot()
        states[settings.parent.name] = root.find('k:entry[@key="state"]', NS).get("value")
    if len(states) != 7 or any(value != "EXECUTED" for value in states.values()):
        raise ValueError(f"Les sept nœuds KNIME ne sont pas tous exécutés : {states}")
    predicted = rows(WORKFLOW / "results/predictions.csv")
    validation = rows(ROOT / "workflows/lowcode/validation.csv")
    if len(predicted) != len(validation):
        raise ValueError("Nombre de prédictions incorrect.")
    for actual, expected in zip(predicted, validation, strict=True):
        if any(not math.isclose(float(actual[key]), float(value), abs_tol=1e-9) for key, value in expected.items()):
            raise ValueError("Les entrées KNIME diffèrent de la validation commune.")
    errors = [float(row["Prediction (growth)"]) - float(row["growth"]) for row in predicted]
    mae = sum(abs(error) for error in errors) / len(errors)
    rmse = math.sqrt(sum(error ** 2 for error in errors) / len(errors))
    scores = {row["row ID"]: float(row["Prediction (growth)"]) for row in rows(WORKFLOW / "results/metrics.csv")}
    if not math.isclose(mae, scores["mean absolute error"]) or not math.isclose(rmse, scores["root mean squared error"]):
        raise ValueError("Les métriques KNIME ne correspondent pas aux prédictions exportées.")
    report = {
        "engine": "KNIME", "version": "5.8.5", "checked_at": datetime.now(timezone.utc).isoformat(),
        "execution": "native_batch_completed", "workflow": "workflows/maroc-connect.knwf",
        "mae": mae, "rmse": rmse, "train_rows": split["train_rows"], "validation_rows": len(predicted),
        "validation_start": split["validation_start"], "validation_end": split["validation_end"],
        "target": "growth", "holdout_used": False,
        "protocol": "Origine fixe, mêmes exports chronologiques que FLAML, H2O et Orange ; distinct du backtest expanding-window principal.",
        "model": {"kind": "Random Forest Regression", "trees": 120, "max_depth": 3, "seed": 42},
        "promotion": "manual_review_required", "source_sha256": fingerprints, "native_node_states": states,
    }
    (ROOT / "reports/benchmark-knime.json").write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
    print(json.dumps(report, ensure_ascii=False, indent=2))
    return report


if __name__ == "__main__":
    validate()

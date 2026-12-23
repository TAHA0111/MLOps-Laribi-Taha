from __future__ import annotations

import os
import shutil
import time
from pathlib import Path

import joblib
import numpy as np
import pandas as pd

from maroc_connect.common import ROOT, code_digest, config, digest, read_json, revision, utcnow, write_json
from maroc_connect.data import load_series
from maroc_connect.model import FEATURES, GrowthForecaster, ReferenceForecaster, predict_next, supervised


def backtest(frame: pd.DataFrame, kind: str, start: int, end: int, seed=42) -> tuple[dict, list]:
    """Expanding window : à chaque origine, seules les lignes strictement antérieures sont visibles."""
    observations = []
    for i in range(start, end):
        history = frame.iloc[:i]
        truth = float(frame.subscriptions.iloc[i])
        prediction = predict_next(history, int(frame.quarter.iloc[i][-1]), kind, seed)
        # Dénominateur MASE calculé séparément sur chaque fenêtre d'entraînement.
        scale = float(np.abs(np.diff(history.subscriptions)).mean())
        observations.append({"quarter": frame.quarter.iloc[i], "actual": truth, "prediction": prediction,
                             "error": truth - prediction, "scaled_absolute_error": abs(truth - prediction) / scale,
                             "last_training_quarter": history.quarter.iloc[-1]})
    errors = np.array([o["error"] for o in observations])
    return {"mae": float(np.abs(errors).mean()), "rmse": float(np.sqrt(np.square(errors).mean())),
            "mase": float(np.mean([o["scaled_absolute_error"] for o in observations]))}, observations


def select(root: Path = ROOT) -> dict:
    p = config(root)
    frame = load_series(root)
    training = p["training"]
    end = len(frame) - training["holdout_quarters"]
    start = end - training["validation_quarters"]
    if start < training["min_train"]:
        raise ValueError("Historique insuffisant pour les fenêtres demandées.")
    results = {}
    for kind in training["candidates"]:
        metrics, observations = backtest(frame, kind, start, end, training["seed"])
        results[kind] = {**metrics, "observations": observations}
    best = min(results, key=lambda k: results[k]["mae"])
    candidate = {"selected": best, "validation": results, "validation_start": frame.quarter.iloc[start],
                 "validation_end": frame.quarter.iloc[end - 1], "holdout_start": frame.quarter.iloc[end],
                 "holdout_quarters": training["holdout_quarters"], "source_sha256": digest(root / "data/raw/parc_internet.xlsx"),
                 "params_sha256": digest(root / "params.yaml"), "code_revision": revision(root)}
    write_json(root / "reports/selection.json", candidate)
    return candidate


def quality_gate(metrics: dict, baseline: dict, limits: dict, incumbent: dict | None = None) -> dict:
    gain = 1 - metrics["mae"] / max(baseline["mae"], 1e-9)
    checks = {"finite": bool(all(np.isfinite(v) for v in metrics.values())),
              "mase": metrics["mase"] <= limits["max_mase"],
              "gain_vs_naive": gain >= limits["min_gain_vs_naive"]}
    if incumbent:
        checks["champion"] = metrics["mae"] <= incumbent["mae"] * (1 + limits["max_regression_vs_champion"])
    return {"passed": all(checks.values()), "checks": checks, "gain_vs_naive": gain}


def evaluate(root: Path = ROOT, tracking: bool = True) -> dict:
    p = config(root)
    selected = read_json(root / "reports/selection.json")
    if selected["source_sha256"] != digest(root / "data/raw/parc_internet.xlsx"):
        raise ValueError("Les données ont changé depuis la sélection.")
    if selected["params_sha256"] != digest(root / "params.yaml"):
        raise ValueError("Les paramètres ont changé depuis la sélection.")
    frame = load_series(root)
    kind = selected["selected"]
    start = len(frame) - p["training"]["holdout_quarters"]
    metrics, observations = backtest(frame, kind, start, len(frame), p["training"]["seed"])
    baseline, _ = backtest(frame, "naive", start, len(frame))
    incumbent = None
    champion = root / "models/current.json"
    if champion.exists():
        old = read_json(champion)
        incumbent, _ = backtest(frame, old["kind"], start, len(frame), p["training"]["seed"])
    gate = quality_gate(metrics, baseline, p["validation"], incumbent)
    stamp = utcnow().replace(":", "").replace("-", "").replace(".", "")[:21]
    run_id = f"{stamp}-{selected['source_sha256'][:8]}"
    X, y = supervised(frame)
    if kind in {"naive", "drift", "seasonal"}:
        drift = float((frame.subscriptions.iloc[-1] - frame.subscriptions.iloc[0]) / (len(frame) - 1))
        estimator = ReferenceForecaster(kind, drift).fit(X, y)
    else:
        estimator = GrowthForecaster(kind, p["training"]["seed"]).fit(X, y)
    bundle = {"schema_version": 1, "version": run_id, "kind": kind, "estimator": estimator,
              "history": frame.to_dict(orient="records"), "feature_names": FEATURES,
              "source_sha256": selected["source_sha256"], "last_quarter": frame.quarter.iloc[-1],
              "code_sha256": code_digest(root), "environment_sha256": digest(root / "uv.lock"),
              "trained_at": utcnow(), "code_revision": revision(root), "metrics": metrics,
              "validation_metrics": {k: v for k, v in selected["validation"][kind].items() if k != "observations"},
              "validation_abs_errors": [abs(o["error"]) for o in selected["validation"][kind]["observations"]]}
    from maroc_connect.serving import forecast
    latencies = []
    for _ in range(15):
        before = time.perf_counter()
        forecast(bundle)
        latencies.append((time.perf_counter() - before) * 1000)
    p95 = float(np.quantile(latencies, .95))
    gate["checks"]["latency"] = p95 <= p["validation"]["max_latency_ms"]
    gate["passed"] = all(gate["checks"].values())
    report = {"run_id": run_id, "selected": kind, "test": metrics, "naive_test": baseline,
              "code_sha256": bundle["code_sha256"], "environment_sha256": bundle["environment_sha256"],
              "champion_test": incumbent, "latency_p95_ms": p95, "gate": gate,
              "holdout_predictions": observations, "selection": selected,
              "protocol": "Sélection sur validation uniquement ; test terminal en walk-forward ; réajustement final sur tout l'historique.",
              "vintage_warning": "Valeurs révisées de la publication courante ; dates de publication historiques non reconstituées."}
    candidate_dir = root / "models/candidates" / run_id
    candidate_dir.mkdir(parents=True, exist_ok=False)
    joblib.dump(bundle, candidate_dir / "bundle.joblib")
    report["bundle_sha256"] = digest(candidate_dir / "bundle.joblib")
    if tracking:
        report["mlflow"] = track(root, bundle, report, X)
    write_json(root / "reports/evaluation.json", report)
    write_json(root / "reports/runs" / f"{run_id}.json", report)
    return report


def track(root, bundle, report, X) -> dict:
    import mlflow
    import mlflow.sklearn
    from mlflow.models import infer_signature
    uri = os.environ.get("MLFLOW_TRACKING_URI", f"sqlite:///{(root / 'mlflow.db').as_posix()}")
    mlflow.set_tracking_uri(uri)
    mlflow.set_experiment("maroc-connect")
    with mlflow.start_run(run_name=report["run_id"]) as run:
        mlflow.log_params({"kind": bundle["kind"], "holdout_quarters": report["selection"]["holdout_quarters"]})
        mlflow.set_tags({"source_sha256": bundle["source_sha256"], "git_commit": bundle["code_revision"],
                         "gate_passed": str(report["gate"]["passed"]), "data_vintage": "latest-publication"})
        mlflow.log_metrics({f"test_{k}": v for k, v in report["test"].items()})
        mlflow.log_metrics({f"validation_{k}": v for k, v in bundle["validation_metrics"].items()})
        mlflow.log_dict(report, "evaluation.json")
        mlflow.log_artifact(str(root / "reports/data-audit.json"))
        mlflow.log_artifact(str(root / "params.yaml"))
        result = {"run_id": run.info.run_id, "tracking_uri": uri}
        # Les candidats appris sont ajustés avant le test terminal ; seul leur score de validation est comparé.
        selection_frame = load_series(root).iloc[:-report["selection"]["holdout_quarters"]]
        candidate_X, candidate_y = supervised(selection_frame)
        for kind, scores in report["selection"]["validation"].items():
            with mlflow.start_run(run_name=kind, nested=True):
                mlflow.log_param("kind", kind)
                mlflow.log_metrics({f"validation_{k}": v for k, v in scores.items() if k != "observations"})
                if kind not in {"naive", "drift", "seasonal"}:
                    fitted = GrowthForecaster(kind, config(root)["training"]["seed"]).fit(candidate_X, candidate_y)
                    mlflow.sklearn.log_model(fitted, name="candidate", input_example=candidate_X[-1:],
                        code_paths=[str(root / "src/maroc_connect")],
                        serialization_format="cloudpickle",
                        signature=infer_signature(candidate_X, fitted.predict(candidate_X)))
        if bundle["estimator"] is not None:
            info = mlflow.sklearn.log_model(bundle["estimator"], name="forecast",
                input_example=X[-1:], signature=infer_signature(X, bundle["estimator"].predict(X)),
                code_paths=[str(root / "src/maroc_connect")],
                serialization_format="cloudpickle",
                pip_requirements=[f"scikit-learn=={__import__('sklearn').__version__}",
                                  f"numpy=={np.__version__}", f"pandas=={pd.__version__}"])
            model_version = mlflow.register_model(info.model_uri, "maroc-connect-internet")
            mlflow.MlflowClient().set_registered_model_alias("maroc-connect-internet", "candidate", model_version.version)
            result.update({"model_version": model_version.version, "model_uri": info.model_uri})
        mlflow.log_artifact(str(root / "models/candidates" / report["run_id"] / "bundle.joblib"))
    return result


def promote(root: Path = ROOT) -> dict:
    """Promotion explicite après la règle de qualité ; conserve le pointeur précédent."""
    report = read_json(root / "reports/evaluation.json")
    if not report["gate"]["passed"]:
        raise ValueError("Promotion refusée par les contrôles de qualité.")
    if report["selection"]["source_sha256"] != digest(root / "data/raw/parc_internet.xlsx"):
        raise ValueError("Données modifiées depuis l'évaluation.")
    if report["selection"]["params_sha256"] != digest(root / "params.yaml"):
        raise ValueError("Paramètres modifiés depuis l'évaluation.")
    if report.get("code_sha256") != code_digest(root) or report.get("environment_sha256") != digest(root / "uv.lock"):
        raise ValueError("Code ou environnement modifié depuis l'évaluation.")
    path = root / "models/candidates" / report["run_id"] / "bundle.joblib"
    if digest(path) != report["bundle_sha256"]:
        raise ValueError("Artefact candidat modifié.")
    current = root / "models/current.json"
    if current.exists():
        previous = read_json(current)
        if previous["run_id"] == report["run_id"]:
            return previous
        previous_path = root / previous["path"]
        if previous_path.exists():
            archived = root / "models/releases" / previous["run_id"] / "bundle.joblib"
            archived.parent.mkdir(parents=True, exist_ok=True)
            if not archived.exists():
                shutil.copy2(previous_path, archived)
            previous["path"] = archived.relative_to(root).as_posix()
        old_report = root / "reports/runs" / f"{previous['run_id']}.json"
        if "mlflow" not in previous and old_report.exists():
            previous["mlflow"] = read_json(old_report).get("mlflow", {})
        write_json(root / "models/previous.json", previous)
    archived = root / "models/releases" / report["run_id"] / "bundle.joblib"
    archived.parent.mkdir(parents=True, exist_ok=True)
    if archived.exists() and digest(archived) != report["bundle_sha256"]:
        raise ValueError("Une release immuable de même identifiant existe avec une autre empreinte.")
    if not archived.exists():
        shutil.copy2(path, archived)
    release = {"run_id": report["run_id"], "kind": report["selected"], "path": archived.relative_to(root).as_posix(),
               "sha256": report["bundle_sha256"], "source_sha256": report["selection"]["source_sha256"],
               "promoted_at": utcnow(), "metrics": report["test"], "mlflow": report.get("mlflow", {})}
    write_json(current, release)
    if report.get("mlflow", {}).get("model_version"):
        import mlflow
        mlflow.set_tracking_uri(report["mlflow"]["tracking_uri"])
        mlflow.MlflowClient().set_registered_model_alias("maroc-connect-internet", "champion", report["mlflow"]["model_version"])
    return release


def rollback(root: Path = ROOT) -> dict:
    previous = read_json(root / "models/previous.json")
    path = root / previous["path"]
    if digest(path) != previous["sha256"]:
        raise ValueError("Empreinte de la version précédente invalide.")
    current = read_json(root / "models/current.json")
    if previous.get("mlflow", {}).get("model_version"):
        import mlflow
        mlflow.set_tracking_uri(previous["mlflow"]["tracking_uri"])
        mlflow.MlflowClient().set_registered_model_alias("maroc-connect-internet", "champion", previous["mlflow"]["model_version"])
    write_json(root / "models/current.json", previous)
    write_json(root / "models/previous.json", current)
    return previous

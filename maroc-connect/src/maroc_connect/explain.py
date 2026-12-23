from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from maroc_connect.common import ROOT, write_json
from maroc_connect.model import FEATURES, features, supervised
from maroc_connect.serving import forecast, load_bundle


def explain(root=ROOT, bundle_override=None, output_name="explain"):
    bundle = bundle_override if bundle_override is not None else load_bundle(root)
    output = root / "reports" / output_name
    output.mkdir(parents=True, exist_ok=True)
    frame = pd.DataFrame(bundle["history"])
    report = {"model_version": bundle["version"], "forecast": forecast(bundle),
              "causal_warning": "Les contributions décrivent le modèle et ne démontrent pas une causalité."}
    fig, ax = plt.subplots(figsize=(10, 4))
    ax.plot(frame.quarter, frame.subscriptions / 1e6, color="#167466", lw=2)
    ax.set_xticks(range(0, len(frame), 8), frame.quarter.iloc[::8], rotation=45)
    ax.set(ylabel="Millions d'abonnements", title="Maroc · Parc Internet ANRT")
    fig.tight_layout()
    fig.savefig(output / "history.png", dpi=160)
    plt.close(fig)
    model = bundle["estimator"]
    if model is not None and bundle["kind"] not in {"naive", "drift", "seasonal"}:
        import shap
        from lime.lime_tabular import LimeTabularExplainer
        X, _ = supervised(frame)
        background = X[-32:]
        period = pd.Period(bundle["last_quarter"], freq="Q") + 1
        point = features(frame.subscriptions, period.quarter).reshape(1, -1)

        def predict_delta(values):
            values = np.asarray(values)
            return model.predict(values) - values[:, 0]

        explainer = shap.KernelExplainer(predict_delta, background)
        local = np.asarray(explainer.shap_values(point, nsamples=256, silent=True)).reshape(-1)
        global_values = np.asarray(explainer.shap_values(X[-12:], nsamples=128, silent=True))
        report["shap_delta"] = dict(zip(FEATURES, local.tolist(), strict=True))
        report["shap_base_delta"] = float(np.asarray(explainer.expected_value).reshape(-1)[0])
        report["shap_reconstruction_error"] = float(abs(local.sum() + report["shap_base_delta"] - predict_delta(point)[0]))
        fig, ax = plt.subplots(figsize=(8, 4))
        order = np.argsort(np.abs(local))
        ax.barh(np.array(FEATURES)[order], local[order] / 1000, color=["#167466" if v >= 0 else "#c86745" for v in local[order]])
        ax.set(xlabel="Contribution à la croissance prévue (milliers)", title=f"Prévision {period} · SHAP")
        fig.tight_layout()
        fig.savefig(output / "shap-local.png", dpi=160)
        plt.close(fig)
        report["shap_global_mean_abs"] = dict(zip(FEATURES, np.abs(global_values).mean(axis=0).tolist(), strict=True))
        # LIME : perturbations de variables corrélées, interprétation prudente et stabilité mesurée.
        lime_weights = []
        for seed in range(5):
            lime = LimeTabularExplainer(background, feature_names=FEATURES, mode="regression", random_state=seed,
                                        discretize_continuous=False)
            explanation = lime.explain_instance(point[0], predict_delta, num_features=len(FEATURES), num_samples=1500)
            lime_weights.append(dict(explanation.local_exp[1]))
        report["lime_weight_std"] = {name: float(np.std([weights.get(i, 0) for weights in lime_weights])) for i, name in enumerate(FEATURES)}
        grid = np.linspace(np.quantile(background[:, 1], .1), np.quantile(background[:, 1], .9), 25)
        pdp = []
        for value in grid:
            altered = background.copy()
            altered[:, 1] = value
            # Maintient la moyenne des quatre variations cohérente avec les variations simulées.
            altered[:, 5] = altered[:, 1:5].mean(axis=1)
            pdp.append(float(predict_delta(altered).mean()))
        report["pdp_delta_1"] = {"grid": grid.tolist(), "mean_predicted_growth": pdp,
                                 "warning": "Scénarios statistiques ; certaines combinaisons restent hors distribution."}
    else:
        report["explanation"] = f"Référence interprétable : {bundle['kind']}. Aucun SHAP artificiel sur une règle déterministe."
    write_json(output / "explanations.json", report)
    return report

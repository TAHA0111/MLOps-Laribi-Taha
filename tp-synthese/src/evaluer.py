"""
Phase C - Etape 3/3 : EVALUATION.

Lit le modele (models/model.pkl) et le jeu de test (data/prepare/test.csv),
ecrit :
    reports/metrics.json     -> f1, precision, recall, roc_auc
    reports/confusion.png    -> matrice de confusion en image

Usage :  python src/evaluer.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import matplotlib
matplotlib.use("Agg")                     # aucune fenetre graphique
import matplotlib.pyplot as plt
import joblib
import json
import pandas as pd
from sklearn.metrics import (ConfusionMatrixDisplay, confusion_matrix,
                             f1_score, precision_score, recall_score,
                             roc_auc_score)

from communs import charger_params, chemin, dossier, log

COLONNE_CIBLE = "generique"


def main():
    P = charger_params()
    dossier("reports")

    # --- entrees ---
    modele = joblib.load(chemin("models/model.pkl"))
    test = pd.read_csv(chemin("data/prepare/test.csv"))
    X = test.drop(columns=[COLONNE_CIBLE])
    y = test[COLONNE_CIBLE].astype("int64")

    # --- predictions et metriques ---
    pred = modele.predict(X)
    mets = {
        "f1": round(f1_score(y, pred), 4),
        "precision": round(precision_score(y, pred), 4),
        "recall": round(recall_score(y, pred), 4),
    }
    if hasattr(modele, "predict_proba"):
        mets["roc_auc"] = round(roc_auc_score(y, modele.predict_proba(X)[:, 1]), 4)

    tn, fp, fn, tp = confusion_matrix(y, pred).ravel()
    mets["matrice_confusion"] = {"vn": int(tn), "fp": int(fp),
                                 "fn": int(fn), "vp": int(tp)}
    mets["n_test"] = int(len(test))
    mets["seuil_validation"] = P["validation"]["seuil_f1"]

    with open(chemin("reports/metrics.json"), "w", encoding="utf-8") as f:
        json.dump(mets, f, indent=2, ensure_ascii=False)

    # --- artefact image : matrice de confusion ---
    figure, ax = plt.subplots(figsize=(5.2, 4.4))
    ConfusionMatrixDisplay.from_predictions(
        y, pred, display_labels=["Princeps (0)", "Generique (1)"],
        cmap="Blues", colorbar=False, ax=ax, values_format="d")
    ax.set_title(f"Matrice de confusion - F1 = {mets['f1']:.4f}", fontsize=11)
    figure.tight_layout()
    figure.savefig(chemin("reports/confusion.png"), dpi=130, bbox_inches="tight")
    plt.close(figure)

    # --- artefact image : importance des variables (si le modele les expose) ---
    try:
        estimateur = modele[-1] if hasattr(modele, "steps") else modele
        if hasattr(estimateur, "feature_importances_"):
            importances = pd.Series(estimateur.feature_importances_, index=X.columns)
            importances = importances.sort_values(ascending=False)
            figure, ax = plt.subplots(figsize=(7.2, 4.6))
            importances.head(12).plot.barh(ax=ax, color="#2E6E8E")
            ax.invert_yaxis()
            ax.set_title("Importance des variables (arbre de decision / boosting)", fontsize=11)
            ax.set_xlabel("importance")
            figure.tight_layout()
            figure.savefig(chemin("reports/importances.png"), dpi=130, bbox_inches="tight")
            plt.close(figure)
            importances.round(4).to_json(chemin("reports/importances.json"),
                                          force_ascii=False, indent=2)
    except Exception as exc:      # l'importance n'est pas toujours disponible
        print(f"(pas de graphique d'importance : {exc})")

    print(f"evaluation : f1={mets['f1']} precision={mets['precision']} "
          f"recall={mets['recall']} roc_auc={mets.get('roc_auc', '-')}")
    print(f"  matrice de confusion : VN={tn} FP={fp} FN={fn} VP={tp}")
    print("  metriques ecrites dans reports/metrics.json")
    print("  matrice de confusion ecrit dans reports/confusion.png")
    log("etape 3 (evaluation) terminee")


if __name__ == "__main__":
    main()

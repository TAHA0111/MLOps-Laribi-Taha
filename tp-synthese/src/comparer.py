"""
Phase B - Comparaison des familles d'algorithmes, chaque essai trace dans MLflow.

Un run par algorithme dans l'experimentation `medicaments-exploration`.
Pour chaque run on journalise :
  * des parametres : nom de l'algorithme, famille, nombre de variables, ...
  * des metriques  : f1, precision, recall, roc_auc, duree d'entrainement
  * deux tags      : le jeu de donnees et sa source

Mise a l'echelle : les algorithmes bases sur les distances (KNN) ou les
marges (SVC, regression logistique, MLP) sont encapsules dans un
`Pipeline(StandardScaler, estimateur)`. Le scaler est ajuste sur le jeu
d'ENTRAINEMENT uniquement : aucune information du test ne fuit.

Usage :  python src/comparer.py
"""

import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import mlflow
import pandas as pd
from sklearn.metrics import (confusion_matrix, f1_score, precision_score,
                             recall_score, roc_auc_score)
from sklearn.model_selection import train_test_split

from communs import charger_params, chemin, dossier, log
from modeles import ALGORITHMES, construire
from variables import VARIABLES, charger_brut, construire_variables


def main():
    P = charger_params()
    prep = P["preparation"]
    hp = P["entrainement"]["hyperparametres"]
    echelle = set(P["entrainement"]["necessite_mise_a_echelle"])
    d = P["donnees"]

    mlflow.set_tracking_uri(P["projet"]["tracking_uri"])
    mlflow.set_experiment(P["mlflow"]["experience_exploration"])

    # ------------------------------------------------------------------ #
    # 1. Donnees : MEME preparation que le pipeline (fonction unique)
    # ------------------------------------------------------------------ #
    df = charger_brut(chemin(d["fichier_brut"]))
    X, y = construire_variables(df)
    Xtr, Xte, ytr, yte = train_test_split(
        X, y,
        test_size=prep["test_size"],
        random_state=prep["random_state"],
        stratify=y if prep.get("stratify") else None,
    )
    print(f"decoupage : {len(Xtr)} lignes train / {len(Xte)} lignes test "
          f"({X.shape[1]} variables)")

    # ------------------------------------------------------------------ #
    # 2. Un run par algorithme
    # ------------------------------------------------------------------ #
    lignes = []
    for cle, (libelle, famille) in ALGORITHMES.items():
        t0 = time.perf_counter()
        with mlflow.start_run(run_name=cle):
            modele = construire(cle, hp.get(cle, {}), mise_a_echelle=cle in echelle)
            modele.fit(Xtr, ytr)
            duree = time.perf_counter() - t0

            pred = modele.predict(Xte)
            mets = {
                "f1": f1_score(yte, pred),
                "precision": precision_score(yte, pred),
                "recall": recall_score(yte, pred),
            }
            if hasattr(modele, "predict_proba"):
                mets["roc_auc"] = roc_auc_score(yte, modele.predict_proba(Xte)[:, 1])
            mets["duree_entrainement_s"] = duree

            mlflow.log_params({
                "algorithme": cle,
                "algorithme_libelle": libelle,
                "famille": famille,
                "n_variables": X.shape[1],
                "n_variables_construites": len(VARIABLES),
                "mise_a_echelle": cle in echelle,
                "test_size": prep["test_size"],
                "random_state": prep["random_state"],
                **{f"hp_{k}": v for k, v in (hp.get(cle, {}) or {}).items()},
            })
            mlflow.log_metrics(mets)
            mlflow.set_tags({
                "jeu_de_donnees": "referentiel des medicaments CNOPS 2014 (5 917 lignes)",
                "source": "Portail Open Data du Maroc - data.gov.ma - producteur CNOPS",
                "phase": "B - comparaison d'algorithmes",
                "auteur": P["projet"]["auteur"],
                "md5_jeu": d["md5_attendu"],
            })

            tn, fp, fn, tp = confusion_matrix(yte, pred).ravel()
            print(f"{cle:9s} ({libelle:38s}) F1={mets['f1']:.4f} "
                  f"P={mets['precision']:.4f} R={mets['recall']:.4f} "
                  f"duree={duree:.2f}s   [VN={tn} FP={fp} FN={fn} VP={tp}]")
            lignes.append({
                "run_id": mlflow.active_run().info.run_id,
                "algorithme": cle,
                "libelle": libelle,
                "famille": famille,
                "f1": round(mets["f1"], 4),
                "precision": round(mets["precision"], 4),
                "recall": round(mets["recall"], 4),
                "roc_auc": round(mets.get("roc_auc", float("nan")), 4),
                "duree_s": round(duree, 3),
                "mise_a_echelle": cle in echelle,
            })

    # ------------------------------------------------------------------ #
    # 3. Tableau de synthese
    # ------------------------------------------------------------------ #
    tableau = pd.DataFrame(lignes).sort_values("f1", ascending=False)
    dossier("reports")
    tableau.to_csv(chemin("reports/comparaison_algorithmes.csv"), index=False,
                   encoding="utf-8")
    print()
    print("=" * 100)
    print("TABLEAU DE SYNTHESE - PHASE B")
    print("=" * 100)
    print(tableau.to_string(index=False))
    meilleur = tableau.iloc[0]
    print()
    print(f"Meilleur algorithme : {meilleur['algorithme']} ({meilleur['libelle']}) "
          f"avec F1 = {meilleur['f1']} - famille : {meilleur['famille']}")
    print(f"Seuil de validation du pipeline : {P['validation']['seuil_f1']} "
          f"-> {'ATTEINT' if meilleur['f1'] >= P['validation']['seuil_f1'] else 'NON ATTEINT'}")
    print(f"Tableau enregistre dans reports/comparaison_algorithmes.csv")
    log("comparaison terminee")


if __name__ == "__main__":
    main()

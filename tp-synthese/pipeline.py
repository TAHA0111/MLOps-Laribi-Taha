"""
Phase C - PIPELINE MLOps a trois etapes, avec regle de validation.

Enchainement :
    1. run PARENT  `pipeline` dans l'experimentation `medicaments-pipeline`
    2. trois runs ENFANTS imbriques : preparer, entrainer, evaluer
    3. journalisation des parametres, des metriques et de la matrice de confusion
       sur le run PARENT
    4. REGLE DE VALIDATION : le modele n'est enregistre au registre que si
       son F1 (jeu de test) est >= au seuil lu dans params.yaml.
       - modele accepte  : journalise + enregistre au registre `medicament-generique`
       - modele refuse   : tag `statut=refuse`, rien au registre,
                           le programme se termine avec un code de sortie != 0
                           (une exception est levee : MLflow marque le run en
                           echec, et l'interpreteur sort avec le code 1).

Le modele journalise porte une SIGNATURE : une entree double par variable
(19 entrees) et une sortie long (0 = princeps, 1 = generique).

Usage :  python pipeline.py
"""

import json
import os
import subprocess
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "src"))

import joblib
import mlflow
import mlflow.sklearn
import pandas as pd
from mlflow import MlflowClient
from mlflow.models import infer_signature

from communs import charger_params, chemin, log

COLONNE_CIBLE = "generique"

# Types declares comme fiables pour le format securise skops de MLflow 3.16+.
# Le message d'erreur de skops nomme lui-meme les types a declarer : on suit
# exactement cette recommandation plutot que de changer de format.
SKOPS_TRUSTED_TYPES = [
    "sklearn.tree._tree.Tree",
    "sklearn.tree._classes.Tree",
    "sklearn.ensemble._hist_gradient_boosting.predictor.TreePredictor",
    "sklearn.ensemble._hist_gradient_boosting._predictor.TreePredictor",
    "sklearn.neighbors._base.KNeighborsClassifier",
    "sklearn.svm._classes.SVC",
    "sklearn.neural_network._mlp.MLPClassifier",
    "sklearn.linear_model._logistic.LogisticRegression",
    "sklearn.ensemble._hist_gradient_boosting.HistGradientBoostingClassifier",
    "sklearn.naive_bayes._gaussian.GaussianNB",
    "numpy.core.multiarray._reconstruct",
    "numpy.ndarray",
    "numpy.dtype",
]

ETAPES = ["preparer", "entrainer", "evaluer"]


def main():
    P = charger_params()
    seuil = P["validation"]["seuil_f1"]          # lu dans params.yaml, JAMAIS en dur
    nom_modele = P["registre"]["nom_modele"]
    algo = P["entrainement"]["algorithme"]

    # --- parametres en ligne de commande (option -P de `mlflow run`) -------
    # Ils surchargent params.yaml : changer d'algorithme ne demande donc
    # toujours AUCUNE modification du code.
    args = sys.argv[1:]
    for i, a in enumerate(args):
        if a == "--algorithme" and i + 1 < len(args):
            algo = args[i + 1]
            P["entrainement"]["algorithme"] = algo
        if a == "--seuil" and i + 1 < len(args):
            seuil = float(args[i + 1])
            P["validation"]["seuil_f1"] = seuil
    print(f"algorithme retenu : {algo} | seuil de validation : {seuil}")

    mlflow.set_tracking_uri(P["projet"]["tracking_uri"])
    mlflow.set_experiment(P["mlflow"]["experience_pipeline"])

    # Si le script est lance par `mlflow run`, un run parent existe deja :
    # on cree le run `pipeline` IMBRIQUE dedans. Sinon c'est le run racine.
    if mlflow.active_run() is not None:
        parent = mlflow.start_run(run_name="pipeline", nested=True)
    else:
        parent = mlflow.start_run(run_name="pipeline")

    with parent:
        parent_id = mlflow.active_run().info.run_id
        mlflow.set_tags({
            "phase": "C - pipeline en 3 etapes",
            "auteur": P["projet"]["auteur"],
            "jeu_de_donnees": "referentiel des medicaments CNOPS 2014 (5 917 lignes)",
            "source": "Portail Open Data du Maroc - data.gov.ma - producteur CNOPS",
            "md5_jeu": P["donnees"]["md5_attendu"],
            "algorithme": algo,
        })
        print(f"run parent pipeline : {parent_id}")

        # --- les trois etapes, chacune dans un run ENFANT imbrique ---------
        for etape in ETAPES:
            with mlflow.start_run(run_name=etape, nested=True):
                print(f"\n--- etape {etape} (run enfant) ---", flush=True)
                sys.stdout.flush()
                subprocess.run([sys.executable, os.path.join("src", f"{etape}.py")],
                               check=True)

        # --- reprise des resultats de l'etape 3 ---------------------------
        mets = json.load(open(chemin("reports/metrics.json"), encoding="utf-8"))
        prep = P["preparation"]
        hp = P["entrainement"]["hyperparametres"].get(algo, {}) or {}

        mlflow.log_params({
            **{f"prep_{k}": v for k, v in prep.items()},
            **{f"hp_{k}": v for k, v in hp.items()},
            # "algo_selectionne" et non "algorithme" : `mlflow run` journalise
            # deja un parametre nomme "algorithme" (option -P) et MLflow
            # interdit de changer la valeur d'un parametre deja ecrit.
            "algo_selectionne": algo,
            "seuil_f1": seuil,
            "jeu_de_donnees": P["donnees"]["fichier_brut"],
        })
        mlflow.log_metrics({
            "f1": mets["f1"],
            "precision": mets["precision"],
            "recall": mets["recall"],
            **{k: v for k, v in mets.items() if k == "roc_auc"},
        })
        mlflow.log_artifact(chemin("reports/confusion.png"))
        mlflow.log_artifact(chemin("reports/metrics.json"))
        if os.path.exists(chemin("reports/importances.png")):
            mlflow.log_artifact(chemin("reports/importances.png"))

        # --- REGLE DE VALIDATION -------------------------------------------
        f1 = mets["f1"]
        print()
        print(f"regle de validation : F1 {f1} >= seuil {seuil} ?")
        if f1 < seuil:
            mlflow.set_tag("statut", "refuse")
            mlflow.set_tag("motif_refus", f"F1 {f1} < seuil {seuil}")
            print(f"MODELE REFUSE : F1 {f1} < seuil {seuil}")
            print("rien n'est enregistre au registre ; le run porte le tag statut=refuse")
            # Exception (et non SystemExit) : MLflow marque le run en ECHEC et
            # l'interpreteur se termine avec le code de sortie 1.
            raise RuntimeError(f"modele refuse : F1 {f1} < seuil {seuil}")

        # --- ACCEPTATION : signature + enregistrement au registre -----------
        modele = joblib.load(chemin("models/model.pkl"))
        test = pd.read_csv(chemin("data/prepare/test.csv"))
        X_test = test.drop(columns=[COLONNE_CIBLE]).astype("float64")
        exemple = X_test.head(3)
        # La cible est une Series pandas int64 : MLflow la declare "long".
        # (Un tableau numpy donnerait "Tensor('int64', (-1,))".)
        sortie = pd.Series(modele.predict(exemple), dtype="int64")
        signature = infer_signature(exemple, sortie)
        print("\nsignature du modele :")
        print(signature)

        mlflow.set_tag("statut", "accepte")
        # --- Enregistrement au registre, SANS dupliquer une version identique.
        # Si un run accepte porte deja le meme algorithme et le meme F1, on
        # reutilise la version existante au lieu de creer une version
        # identique (evite le spam de versions dans le registre).
        client = MlflowClient()
        version_existante = None
        for v in client.search_model_versions(f"name='{nom_modele}'"):
            try:
                run_source = client.get_run(v.run_id)
            except Exception:
                continue
            meme_algo = run_source.data.tags.get("algorithme") == algo
            meme_f1 = abs(run_source.data.metrics.get("f1", -1) - f1) < 1e-9
            if meme_algo and meme_f1:
                version_existante = v
                break

        if version_existante is not None:
            # Le modele est bien journalise dans le run (onglet Artifacts),
            # mais on ne cree PAS de nouvelle version : elle existe deja.
            mlflow.sklearn.log_model(
                modele, name="model", input_example=exemple, signature=signature,
                skops_trusted_types=SKOPS_TRUSTED_TYPES)
            print(f"\nune version identique existe deja dans le registre "
                  f"({nom_modele} version {version_existante.version}) : "
                  f"aucune nouvelle version n'est creee")
            client.set_registered_model_alias(nom_modele,
                                              P["registre"]["alias_production"],
                                              version_existante.version)
            mlflow.set_tag("version_registre", str(version_existante.version))
        else:
            mlflow.sklearn.log_model(
                modele,
                name="model",
                input_example=exemple,
                signature=signature,
                skops_trusted_types=SKOPS_TRUSTED_TYPES,
                registered_model_name=nom_modele,
            )
            print(f"\nmodele accepte (F1 {f1} >= {seuil}) et enregistre au registre "
                  f"'{nom_modele}'")
        log("pipeline termine avec succes")


if __name__ == "__main__":
    main()

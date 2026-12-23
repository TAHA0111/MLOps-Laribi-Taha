"""
Phase C - Etape 2/3 : ENTRAINEMENT.

Lit UNIQUEMENT data/prepare/train.csv (sortie de l'etape 1) et ecrit
models/model.pkl. Cette etape ne refait JAMAIS le decoupage : c'est ce qui
garrit que l'evaluation portera toujours sur les memes lignes de test.

L'algorithme est choisi par params.yaml : changer d'algorithme ne demande
aucune modification de code.

Usage :  python src/entrainer.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import joblib
import pandas as pd

from communs import charger_params, chemin, dossier, log
from modeles import ALGORITHMES, construire

COLONNE_CIBLE = "generique"


def main():
    P = charger_params()
    ent = P["entrainement"]
    algo = ent["algorithme"]
    if algo not in ALGORITHMES:
        raise SystemExit(f"algorithme inconnu dans params.yaml : {algo}")

    hp = ent["hyperparametres"].get(algo, {}) or {}
    echelle = algo in set(ent["necessite_mise_a_echelle"])

    # --- entree : sortie de l'etape 1, rien d'autre ---
    train = pd.read_csv(chemin("data/prepare/train.csv"))
    X = train.drop(columns=[COLONNE_CIBLE])
    y = train[COLONNE_CIBLE].astype("int64")

    # --- construction puis apprentissage ---
    modele = construire(algo, hp, mise_a_echelle=echelle)
    modele.fit(X, y)

    # --- sortie : l'artefact modele ---
    dossier("models")
    chemin_modele = chemin("models/model.pkl")
    joblib.dump(modele, chemin_modele)
    taille = os.path.getsize(chemin_modele) / 1024

    libelle, famille = ALGORITHMES[algo]
    print(f"entrainement : {libelle} ({famille})")
    print(f"  hyperparametres : {hp}")
    print(f"  mise a l'echelle : {echelle}")
    print(f"  donnees d'apprentissage : {len(X)} lignes x {X.shape[1]} variables")
    print(f"  modele ecrit dans models/model.pkl ({taille:.1f} Ko)")
    log("etape 2 (entrainement) terminee")


if __name__ == "__main__":
    main()

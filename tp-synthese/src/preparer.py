"""
Phase C - Etape 1/3 : PREPARATION.

Lit le fichier XLSX brut, applique la fonction unique de construction des
variables, realise le decoupage et ecrit deux fichiers :
    data/prepare/train.csv
    data/prepare/test.csv

Cette etape ne connait RIEN du modele : elle ne lit que params.yaml.

Usage :  python src/preparer.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import pandas as pd
from sklearn.model_selection import train_test_split

from communs import charger_params, chemin, dossier, log
from variables import VARIABLES, charger_brut, construire_variables

COLONNE_CIBLE = "generique"      # 1 = generique, 0 = princeps


def main():
    P = charger_params()
    prep = P["preparation"]
    d = P["donnees"]

    # --- controle d'integrite du fichier brut (avant toute manipulation) ---
    import hashlib
    fichier = chemin(d["fichier_brut"])
    with open(fichier, "rb") as f:
        md5 = hashlib.md5(f.read()).hexdigest()
    if md5 != d["md5_attendu"]:
        raise SystemExit(f"fichier brut altere : MD5 {md5} != {d['md5_attendu']}")
    print(f"fichier brut verifie (MD5 {md5})")

    # --- lecture + construction des variables (fonction unique) ---
    df = charger_brut(fichier)
    X, y = construire_variables(df)

    # --- decoupage : 25 % pour le test, graine 42 (impose par l'enonce) ---
    strat = y if prep.get("stratify") else None
    Xtr, Xte, ytr, yte = train_test_split(
        X, y, test_size=prep["test_size"], random_state=prep["random_state"],
        stratify=strat)

    # --- ecriture des deux sorties ---
    dossier("data/prepare")
    train = Xtr.copy()
    train[COLONNE_CIBLE] = ytr.to_numpy()
    test = Xte.copy()
    test[COLONNE_CIBLE] = yte.to_numpy()
    train.to_csv(chemin("data/prepare/train.csv"), index=False, encoding="utf-8")
    test.to_csv(chemin("data/prepare/test.csv"), index=False, encoding="utf-8")

    print(f"preparation : {len(train)} lignes train / {len(test)} lignes test "
          f"({X.shape[1]} variables + cible '{COLONNE_CIBLE}')")
    print(f"  train.csv -> {os.path.relpath(chemin('data/prepare/train.csv'), os.getcwd())}")
    print(f"  test.csv  -> {os.path.relpath(chemin('data/prepare/test.csv'), os.getcwd())}")
    log("etape 1 (preparation) terminee")


if __name__ == "__main__":
    main()

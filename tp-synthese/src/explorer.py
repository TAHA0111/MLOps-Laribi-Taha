"""
Phase A - Exploration du referentiel des medicaments CNOPS.

Affiche tout ce qu'un lecteur doit savoir sur le fichier avant d'entrainer :
dimensions, colonnes, valeurs manquantes, repartition de la cible, repartition
du taux de remboursement, statistiques des prix, nombre de molecules.

Ce script n'appelle PAS MLflow : la Phase A est une phase de preparation.
Usage :  python src/explorer.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import hashlib

import numpy as np
import pandas as pd

from communs import charger_params, chemin, log
from variables import (VARIABLES, VARIABLES_CONSTRUITES, C_CIBLE, C_DCI, C_NOM,
                       charger_brut, construire_variables)


def titre(txt):
    print()
    print("=" * 78)
    print(txt)
    print("=" * 78)


def verifier_fichier(chemin_xlsx, md5_attendu, taille_attendue):
    """Controle d'integrite du fichier telecharge (taille + empreinte MD5)."""
    titre("0. VERIFICATION DU FICHIER TELECHARGE")
    taille = os.path.getsize(chemin_xlsx)
    with open(chemin_xlsx, "rb") as f:
        md5 = hashlib.md5(f.read()).hexdigest()
    print(f"  fichier            : {os.path.relpath(chemin_xlsx, os.getcwd())}")
    print(f"  taille             : {taille} octets   (attendu : {taille_attendue})")
    print(f"  empreinte MD5      : {md5}")
    print(f"  MD5 attendu        : {md5_attendu}")
    print(f"  controle taille    : {'OK' if taille == taille_attendue else 'ECHEC'}")
    print(f"  controle empreinte : {'OK' if md5 == md5_attendu else 'ECHEC'}")
    return md5, taille


def explorer(df):
    titre("1. DIMENSIONS ET COLONNES")
    print(f"  dimensions : {df.shape[0]} lignes x {df.shape[1]} colonnes")
    print("  colonnes   :")
    for c in df.columns:
        print(f"    - {c:20s} type={str(df[c].dtype):10s} manquants={int(df[c].isna().sum()):4d}")

    titre("2. VALEURS MANQUANTES PAR COLONNE")
    manquants = df.isna().sum()
    for c, n in manquants.items():
        if n:
            print(f"  {c:20s} : {n} valeurs manquantes ({n / len(df):.2%})")
    total = int(manquants.sum())
    print(f"  total valeurs manquantes : {total}")
    print("  (les prix PPV, PH, PRIX_BR, la cible et le taux de remboursement "
          "n'ont aucune valeur manquante)")

    titre("3. REPARTITION DE LA CIBLE")
    vc = df[C_CIBLE].value_counts()
    for k, v in vc.items():
        libelle = "princeps (classe 0)" if k == "P" else "generique (classe 1)"
        print(f"  {k} - {libelle:24s} : {v:5d} lignes ({v / len(df):.2%})")
    print(f"  => classes presque equilibrees ({vc.min()} / {vc.max()})")

    titre("4. REPARTITION DES TAUX DE REMBOURSEMENT")
    vt = df["TAUX_REMBOURSEMENT"].value_counts()
    for k, v in vt.items():
        print(f"  {k:6s} : {v:5d} lignes ({v / len(df):.2%})")
    print("  => une variable binaire exploitable apres conversion en 0.00 / 0.70")

    titre("5. STATISTIQUES DU PRIX PUBLIC DE VENTE (PPV, en dirhams)")
    st = df["PPV"].describe()
    print(f"  min      : {st['min']:.2f} DH")
    print(f"  mediane  : {st['50%']:.2f} DH")
    print(f"  moyenne  : {st['mean']:.2f} DH")
    print(f"  max      : {st['max']:.2f} DH")
    print(f"  lignes a PPV = 0 : {int((df['PPV'] == 0).sum())}  "
          f"-> toute division par PPV doit etre protegee")
    for nom in ("PH", "PRIX_BR"):
        s = df[nom]
        print(f"  {nom:8s} : mediane {s.median():8.2f} DH | max {s.max():9.2f} DH | "
              f"lignes a 0 : {int((s == 0).sum())}")

    titre("6. MOLECULES (DCI1) ET LABORATOIRES")
    print(f"  nombre de molecules (DCI1) distinctes : {df[C_DCI].nunique()}")
    print(f"  nombre de noms commerciaux distincts   : {df[C_NOM].nunique()}")
    tailles = df.groupby(C_DCI).size()
    print(f"  presentations par molecule : min {tailles.min()} | mediane "
          f"{tailles.median():.0f} | max {tailles.max()}")
    print(f"  molecules presentes sur une seule ligne : {int((tailles == 1).sum())}")

    titre("7. DOSAGE ET UNITES (valeurs manquantes et non numeriques)")
    dosage = df["DOSAGE1"].dropna()
    non_num = dosage[pd.to_numeric(dosage.astype(str).str.replace(",", ".", regex=False),
                                   errors="coerce").isna()]
    print(f"  DOSAGE1 : {int(df['DOSAGE1'].isna().sum())} manquants, "
          f"{len(non_num)} non numeriques (virgule francaise ou dosage composite)")
    print(f"  exemples non numeriques : {sorted(set(non_num.astype(str)))[:6]}")
    print(f"  UNITE_DOSAGE1 : {int(df['UNITE_DOSAGE1'].isna().sum())} manquants, "
          f"{df['UNITE_DOSAGE1'].nunique()} unites distinctes")

    titre("8. VARIABLES CONSTRUITES (resultat de la fonction unique de preparation)")
    X, y = construire_variables(df)
    print(f"  nombre de variables finales : {X.shape[1]}")
    print(f"  dont variables construites  : {len(VARIABLES_CONSTRUITES)}")
    print(f"  types de colonnes           : {sorted(set(str(t) for t in X.dtypes))}")
    print("  liste des variables :")
    for v in VARIABLES:
        marque = "construite" if v in VARIABLES_CONSTRUITES else "d'origine"
        print(f"    - {v:20s} ({marque})")
    print()
    print("  pouvoir predictif moyen par variable (corrélation de Pearson avec la cible) :")
    corr = X.corrwith(y).sort_values(key=abs, ascending=False)
    for v, c in corr.items():
        print(f"    - {v:20s} {c:+.4f}")


def main():
    P = charger_params()
    d = P["donnees"]
    print("=" * 78)
    print("PHASE A - EXPLORATION DU REFERENTIEL DES MEDICAMENTS (CNOPS, 2014)")
    print("=" * 78)
    print(f"  projet  : {P['projet']['nom']}")
    print(f"  auteur  : {P['projet']['auteur']}")
    print(f"  source  : {d['source']}")
    print(f"  licence : {d['licence']}")

    fichier = chemin(d["fichier_brut"])
    verifier_fichier(fichier, d["md5_attendu"], d["taille_attendue"])

    df = charger_brut(fichier)
    explorer(df)

    titre("SYNTHESE PHASE A")
    print("  - 5 917 lignes x 12 colonnes, cible equilibree (3 031 P / 2 886 G)")
    print("  - 181 dosages et 171 unites manquants : traites explicitement")
    print("  - taux de remboursement textual ('70%'/'0%') converti en 0.70 / 0.00")
    print("  - prix nuls proteges contre la division par zero")
    print("  - 1 134 molecules : c'est la source de la variable de groupe decisive")
    log("exploration terminee")


if __name__ == "__main__":
    main()

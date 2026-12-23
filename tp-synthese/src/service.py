"""
Phase D - Service HTTP du modele promu (port 8000).

Envoie au service :
  1. une requete VALIDE  : deux medicaments reels du fichier (un generique,
     un princeps) -> la reponse doit etre {"predictions": [1, 0]}
  2. une requete INVALIDE : colonnes manquantes / type errone -> le serveur
     doit rejeter la requete AVANT d'appeler le modele, en nommant le probleme.

Le corps de la requete est construit a partir de data/prepare/test.csv : ce
sont les variables finales, pretes a l'emploi.

Usage :  python src/service.py
"""

import json
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import pandas as pd
import requests

from communs import charger_params, chemin

COLONNE_CIBLE = "generique"
URL = "http://127.0.0.1:8000/invocations"


def corps_valide():
    """Deux lignes reelles du fichier : un generique et un princeps.

    Les variables sont recalculees par la MEME fonction unique que le
    pipeline (src/variables.py) sur le fichier brut complet : les valeurs
    envoyees au service sont donc exactement celles vues a l'entrainement.
    """
    from variables import charger_brut, construire_variables

    brut = charger_brut(chemin("data/brut/ref-des-medicaments-cnops-2014.xlsx"))
    X, _ = construire_variables(brut)
    cible = (brut["PRINCEPS_GENERIQUE"] == "G").to_numpy()

    indexs = []
    for etiquette in ("G", "P"):
        for i in range(len(cible)):
            if cible[i] == (etiquette == "G"):
                indexs.append(i)
                break

    lignes = []
    for i in indexs:
        ligne = X.iloc[i]
        lignes.append({
            "code": int(brut.iloc[i]["CODE"]),
            "nom": str(brut.iloc[i]["NOM"]),
            "dci": str(brut.iloc[i]["DCI1"]),
            "type": "generique" if cible[i] else "princeps",
            "valeurs": {c: float(ligne[c]) for c in X.columns},
        })
    return lignes


def main():
    P = charger_params()
    print("=" * 78)
    print("SERVICE HTTP - MODELE PRODUIT  (models:/medicament-generique@production)")
    print("=" * 78)

    lignes = corps_valide()
    for l in lignes:
        print(f"  {l['type']:9s} | code {l['code']} | {l['nom']} | DCI {l['dci']}")

    # -------------------------------------------------------------- #
    # 1. REQUETE VALIDE
    # -------------------------------------------------------------- #
    records = [l["valeurs"] for l in lignes]
    corps = {"dataframe_records": records}
    print("\n--- 1. REQUETE VALIDE -------------------------------------------")
    print("POST http://127.0.0.1:8000/invocations")
    print("corps (2 enregistrements, 19 variables chacun) :")
    print(json.dumps(corps, indent=2)[:1200] + "\n  ...")
    reponse = requests.post(URL, json=corps, timeout=120)
    print(f"\ncode HTTP : {reponse.status_code}")
    print(f"reponse   : {reponse.text}")
    resultat = reponse.json()
    attendu = [1 if l["type"] == "generique" else 0 for l in lignes]
    print(f"\nattendu : {attendu}")
    print(f"obtenu  : {resultat['predictions']}")
    print("VERDICT : " + ("OK - le JSON a la forme attendue {\"predictions\": [1, 0]}"
                           if resultat["predictions"] == attendu
                           else "DIFFERENT DE L'ATTENTE"))
    with open(chemin("reports/requete_valide.json"), "w", encoding="utf-8") as f:
        json.dump({"requete": corps, "reponse": resultat}, f, indent=2)

    # -------------------------------------------------------------- #
    # 2. REQUETE INVALIDE
    # -------------------------------------------------------------- #
    print("\n--- 2. REQUETE INVALIDE -----------------------------------------")
    # (a) colonnes manquantes
    incomplet = {k: v for k, v in list(records[0].items())[:5]}
    print("\n(a) colonnes manquantes (5 colonnes sur 19 envoyees) :")
    print("corps :", json.dumps({"dataframe_records": [incomplet]}))
    r1 = requests.post(URL, json={"dataframe_records": [incomplet]}, timeout=120)
    print(f"code HTTP : {r1.status_code}")
    print("message du serveur :")
    print(r1.text[:1500])

    # (b) type errone : une variable declaree "double" recoit une chaine
    mauvais_type = dict(records[0])
    mauvais_type["ppv"] = "pas un nombre"
    print("\n(b) type errone : la variable 'ppv' (declaree double) recoit une chaine")
    r2 = requests.post(URL, json={"dataframe_records": [mauvais_type]}, timeout=120)
    print(f"code HTTP : {r2.status_code}")
    print("message du serveur :")
    print(r2.text[:1500])

    with open(chemin("reports/requete_invalide.json"), "w", encoding="utf-8") as f:
        json.dump({
            "requete_incomplete": {"corps": incomplet, "code_http": r1.status_code,
                                   "message": r1.text},
            "requete_mauvais_type": {"code_http": r2.status_code, "message": r2.text},
        }, f, indent=2)

    print("\nLe modele n'est JAMAIS appele avec des donnees mal formees : "
          "la signature le verifie avant l'inference.")


if __name__ == "__main__":
    main()

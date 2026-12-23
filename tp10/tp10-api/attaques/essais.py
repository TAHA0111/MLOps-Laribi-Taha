"""Rejoue les essais de cle, validation, debit et divulgation sur le TP local."""

import argparse
import os
import re
import time
from collections import Counter

import requests

from appel import BENALI, requete

DICTIONNAIRE = ["", "test", "1234", "123456", "azerty", "password", "secret",
                "api", "apikey", "cle", "admin", "root", "changeme", "cle-tp-2026"]
PIEGES = [
    ("montant negatif", dict(BENALI, montant=-5000)),
    ("nuit = 7", dict(BENALI, nuit=7)),
    ("montant gigantesque", dict(BENALI, montant=1e300)),
    ("champ en plus", dict(BENALI, role="admin")),
    ("montant texte", dict(BENALI, montant="abc")),
    ("champ manquant", {k: v for k, v in BENALI.items() if k != "nuit"}),
]


def dictionnaire(url):
    codes = []
    for i, cle in enumerate(DICTIONNAIRE, 1):
        reponse = requete("POST", url, BENALI, cle)
        codes.append(reponse.status_code)
        print(f"essai {i:2d} cle={cle!r:14} -> {reponse.status_code}")
        if reponse.ok:
            print(f"CLE TROUVEE en {i} essais : {cle!r}")
            break
    else:
        print(f"Echec : aucune des {len(DICTIONNAIRE)} cles n'a fonctionne.")
    return codes


def entrees_piegees(url, cle):
    codes = []
    for nom, corps in PIEGES:
        reponse = requete("POST", url, corps, cle)
        codes.append(reponse.status_code)
        texte = reponse.text.replace("\n", " ")
        print(f"{nom:22} -> {reponse.status_code} {texte[:160]}")
    return codes


def inonder(url, cle, nombre):
    debut = time.perf_counter()
    with requests.Session() as session:
        codes = Counter(requete("POST", url, BENALI, cle, session).status_code for _ in range(nombre))
    print(f"{nombre} requetes en {time.perf_counter() - debut:.2f} s")
    for code, quantite in sorted(codes.items()):
        print(f"HTTP {code} : {quantite}")
    return dict(codes)


def provoquer_erreur(url, cle):
    reponse = requete("POST", url, dict(BENALI, montant="abc"), cle)
    lignes = reponse.text.splitlines()
    print(f"HTTP {reponse.status_code} - {len(reponse.text)} caracteres de reponse")
    for i, ligne in enumerate(lignes[:-1]):
        if re.search(r'File ".*[/\\]api[/\\]', ligne):
            print(ligne.strip())
            print(lignes[i + 1].strip())
    libs = sorted(set(re.findall(r"site-packages[/\\](\w+)", reponse.text)))
    if libs:
        print("Bibliotheques visibles :", ", ".join(libs))
    print("Derniere ligne :", lignes[-1])
    return {"code": reponse.status_code, "longueur": len(reponse.text),
            "trace": "Traceback" in reponse.text}


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("essai", choices=("dictionnaire", "entrees", "inondation", "erreur"))
    parser.add_argument("url")
    parser.add_argument("--cle", default=os.getenv("API_KEY"))
    parser.add_argument("--nombre", type=int, default=100)
    args = parser.parse_args()
    if args.essai == "dictionnaire":
        dictionnaire(args.url)
    elif args.essai == "entrees":
        entrees_piegees(args.url, args.cle)
    elif args.essai == "inondation":
        inonder(args.url, args.cle, args.nombre)
    else:
        provoquer_erreur(args.url, args.cle)

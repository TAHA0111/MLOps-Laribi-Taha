import argparse
import json
import os
from pathlib import Path
from urllib.parse import urlsplit

import requests

RACINE = Path(__file__).resolve().parent
BENALI = {"montant": 1800, "anciennete": 30, "freq_24h": 4, "nuit": 1}


def requete(methode, url, donnees=None, cle=None, session=None):
    if urlsplit(url).hostname not in {"localhost", "127.0.0.1", "::1"}:
        raise ValueError("Le client du TP accepte uniquement les adresses locales.")
    entetes = {"X-API-Key": cle} if cle is not None else {}
    return (session or requests).request(
        methode, url, json=donnees, headers=entetes, timeout=30, allow_redirects=False,
        verify=str(RACINE / "certs" / "client.pem") if url.startswith("https:") else True,
    )


def afficher(reponse):
    print(f"{reponse.status_code} {reponse.reason}")
    print(reponse.text)


def valeur(texte):
    try:
        return json.loads(texte)
    except json.JSONDecodeError:
        return texte


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("methode", choices=("GET", "POST"))
    parser.add_argument("url")
    parser.add_argument("champs", nargs="*")
    parser.add_argument("--cle", default=os.getenv("API_KEY"))
    args = parser.parse_intermixed_args()
    corps = BENALI.copy()
    for modification in args.champs:
        champ, texte = modification.split("=", 1)
        corps[champ] = valeur(texte)
    afficher(requete(args.methode, args.url, corps if args.methode == "POST" else None, args.cle))

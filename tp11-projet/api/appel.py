"""Client HTTP du TP, utilisable aussi avec l'adresse LAN du poste."""
import argparse
import json
import os
import requests

BENALI = {"montant": 1800, "anciennete": 30, "freq_24h": 4, "nuit": 1}

if __name__ == "__main__":
    p = argparse.ArgumentParser()
    p.add_argument("methode", choices=["GET", "POST"])
    p.add_argument("url")
    p.add_argument("champs", nargs="*")
    p.add_argument("--cle", default=os.getenv("API_KEY"))
    args = p.parse_intermixed_args()
    donnees = BENALI.copy()
    for champ in args.champs:
        nom, valeur = champ.split("=", 1)
        donnees[nom] = json.loads(valeur)
    r = requests.request(args.methode, args.url, timeout=8,
                         headers={"X-API-Key": args.cle} if args.cle else {},
                         json=donnees if args.methode == "POST" else None)
    print(r.status_code, r.reason)
    print(r.text)
    r.raise_for_status()

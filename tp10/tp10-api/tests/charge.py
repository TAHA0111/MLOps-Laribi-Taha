import argparse
import json
import os
import statistics
import time
from concurrent.futures import ThreadPoolExecutor
from math import ceil

from appel import BENALI, requete


def mesurer(url, nombre, clients, cle=None):
    def une(_):
        debut = time.perf_counter()
        reponse = requete("POST", url, BENALI, cle)
        duree = (time.perf_counter() - debut) * 1000
        reponse.raise_for_status()
        assert reponse.json()["probabilite"] == 0.8899
        return duree

    debut = time.perf_counter()
    with ThreadPoolExecutor(max_workers=clients) as groupe:
        durees = sorted(groupe.map(une, range(nombre)))
    return {
        "requetes": nombre, "clients": clients,
        "requetes_s": round(nombre / (time.perf_counter() - debut), 2),
        "mediane_ms": round(statistics.median(durees), 2),
        "p95_ms": round(durees[ceil(0.95 * nombre) - 1], 2),
    }


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("url")
    parser.add_argument("nombre", type=int)
    parser.add_argument("clients", type=int)
    args = parser.parse_args()
    if min(args.nombre, args.clients) < 1:
        parser.error("Le nombre de requetes et de clients doit etre positif.")
    print(json.dumps(mesurer(args.url, args.nombre, args.clients, os.getenv("API_KEY")), indent=2))

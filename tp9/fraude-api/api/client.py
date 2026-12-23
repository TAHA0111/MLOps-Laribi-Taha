"""Mesure les reponses du Service Kubernetes pendant une duree donnee."""

import json
import sys
import time
from collections import Counter
from urllib.error import URLError
from urllib.request import Request, urlopen

URL = "http://fraude-api/predict"
CORPS = json.dumps(
    {"montant": 1800, "anciennete": 30, "freq_24h": 4, "nuit": 1}
).encode()


def mesurer(duree):
    par_pod = Counter()
    total_versions = Counter()
    total_erreurs = 0
    fin = time.monotonic() + duree
    while time.monotonic() < fin:
        fin_fenetre = min(fin, time.monotonic() + 2)
        versions, pods, erreurs = Counter(), set(), 0
        while time.monotonic() < fin_fenetre:
            try:
                requete = Request(URL, CORPS, {"Content-Type": "application/json"})
                with urlopen(requete, timeout=2) as reponse:
                    resultat = json.load(reponse)
                if resultat["probabilite"] != 0.8899 or resultat["fraude"] is not True:
                    erreurs += 1
                else:
                    version = "v" + resultat["version"]
                    hote = resultat["hote"]
                    versions[version] += 1
                    pods.add(hote)
                    par_pod[hote] += 1
            except (URLError, TimeoutError, ValueError, KeyError):
                erreurs += 1
            time.sleep(0.05)
        total_versions.update(versions)
        total_erreurs += erreurs
        print(time.strftime("%H:%M:%S"), dict(versions),
              "pods:", len(pods), "erreurs:", erreurs, flush=True)
    print("reponses par pod :", dict(par_pod))
    print("total :", json.dumps({
        "reponses": sum(par_pod.values()),
        "versions": dict(total_versions),
        "erreurs": total_erreurs,
    }))


if __name__ == "__main__":
    mesurer(int(sys.argv[1]) if len(sys.argv) > 1 else 10)

import sys
import time
import statistics
import requests

PORT = sys.argv[1] if len(sys.argv) > 1 else "8100"
URL = f"http://127.0.0.1:{PORT}/invocations"

CORPS = {
    "dataframe_records": [
        {
            "montant": 8500.0,
            "anciennete": 3,
            "freq_24h": 9,
            "nuit": 1
        }
    ]
}

# Premier appel
r = requests.post(URL, json=CORPS, timeout=10)

print("Code HTTP :", r.status_code)
print("Reponse :", r.text)

r.raise_for_status()

# Mesure de 50 appels
latences = []

for i in range(50):
    debut = time.perf_counter()

    response = requests.post(
        URL,
        json=CORPS,
        timeout=10
    )

    response.raise_for_status()

    duree = (time.perf_counter() - debut) * 1000
    latences.append(duree)

latences.sort()

print("Nombre d'appels :", len(latences))
print("Latence mediane :", round(statistics.median(latences), 2), "ms")
print("Latence P95 :", round(latences[int(0.95 * len(latences))], 2), "ms")

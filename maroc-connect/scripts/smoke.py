"""Vérifications réelles HTTP, secrets lus depuis .env sans les afficher."""
import argparse
import concurrent.futures
import json
import statistics
import time
from pathlib import Path

import httpx
from dotenv import dotenv_values

parser = argparse.ArgumentParser()
parser.add_argument("--url", default="http://127.0.0.1:8000")
args = parser.parse_args()
root = Path(__file__).resolve().parents[1]
key = dotenv_values(root / ".env")["API_KEY"]
with httpx.Client(base_url=args.url, timeout=10) as client:
    assert client.get("/ready").status_code == 200
    assert client.get("/v1/model-info").status_code == 401
    info = client.get("/v1/model-info", headers={"X-API-Key": key}).json()


def call(_):
    before = time.perf_counter()
    with httpx.Client(timeout=10) as client:
        response = client.post(f"{args.url}/v1/predict", headers={"X-API-Key": key}, json={"as_of": info["last_quarter"]})
    assert response.status_code == 200, response.text
    data = response.json()
    assert data["lower"] <= data["subscriptions"] <= data["upper"]
    return (time.perf_counter() - before) * 1000, data


with concurrent.futures.ThreadPoolExecutor(max_workers=4) as pool:
    results = list(pool.map(call, range(24)))
times = sorted(t for t, _ in results)
report = {"url": args.url, "requests": len(results), "concurrency": 4,
          "median_ms_including_client_setup": statistics.median(times), "p95_ms_including_client_setup": times[int(len(times) * .95)],
          "forecast": results[0][1]}
print(json.dumps(report, indent=2, ensure_ascii=False))
(root / "reports" / ("smoke-k8s.json" if "8080" in args.url else "smoke-docker.json")).write_text(json.dumps(report, indent=2), encoding="utf-8")

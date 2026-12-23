"""Dernière vérification d'une release locale. Aucun secret n'est écrit au rapport."""
import json
import os
import subprocess
import xml.etree.ElementTree as ET

import httpx
import mlflow
import mlflow.sklearn
import numpy as np
import pandas as pd
from dotenv import dotenv_values

from maroc_connect.common import ROOT, code_digest, digest, read_json, utcnow, write_json
from maroc_connect.model import features
from maroc_connect.serving import forecast, load_bundle

release = read_json(ROOT / "models/current.json")
bundle = load_bundle()
assert bundle["code_sha256"] == code_digest()
assert bundle["environment_sha256"] == digest(ROOT / "uv.lock")
expected = forecast(bundle)
key = dotenv_values(ROOT / ".env")["API_KEY"]
checks = {}
for name, url in [("docker", "http://127.0.0.1:8000"), ("kubernetes", "http://127.0.0.1:8080")]:
    with httpx.Client(base_url=url, headers={"X-API-Key": key}, timeout=15) as client:
        assert client.get("/health").status_code == 200
        response = client.post("/v1/predict", json={"as_of": bundle["last_quarter"]})
        response.raise_for_status()
        actual = response.json()
        assert actual["model_version"] == bundle["version"], (name, actual["model_version"], bundle["version"])
        assert actual["subscriptions"] == expected["subscriptions"]
        assert client.post("/v1/predict", json={"as_of": "2026Q5"}).status_code == 422
        assert client.post("/v1/predict", json={"as_of": "2030Q1"}).status_code == 409
    checks[name] = {"passed": True, "model_version": actual["model_version"], "forecast": actual["subscriptions"]}
mlflow.set_tracking_uri(release["mlflow"]["tracking_uri"])
loaded = mlflow.sklearn.load_model("models:/maroc-connect-internet@champion")

period = pd.Period(bundle["last_quarter"], freq="Q") + 1
X = features([r["subscriptions"] for r in bundle["history"]], period.quarter).reshape(1, -1)
assert np.isclose(loaded.predict(X)[0], expected["subscriptions"])
checks["mlflow_reload"] = {"passed": True, "registry_version": release["mlflow"]["model_version"]}
for name, url in [("dashboard", "http://127.0.0.1:8001"), ("prefect", "http://127.0.0.1:4200/api/health"),
                  ("mlflow_ui", "http://127.0.0.1:5000/health"), ("node_red", "http://127.0.0.1:1880/flows")]:
    response = httpx.get(url, timeout=15)
    assert response.status_code == 200
    checks[name] = {"available": True}
junit = ET.parse(ROOT / "reports/junit.xml").getroot()
suites = list(junit) if junit.tag == "testsuites" else [junit]
checks["tests"] = {"passed": sum(int(s.get("tests", 0)) for s in suites),
                   "failures": sum(int(s.get("failures", 0)) + int(s.get("errors", 0)) for s in suites)}
assert checks["tests"]["failures"] == 0
os.environ["KUBECONFIG"] = str(ROOT / "kubeconfig-local")
pods = json.loads(subprocess.check_output(["kubectl", "-n", "maroc-connect", "get", "pods", "-l", "app=api", "-o", "json"], text=True))
checks["api_replicas"] = len(pods["items"])
if (ROOT / "reports/node-red-trigger.json").exists():
    trigger = read_json(ROOT / "reports/node-red-trigger.json")
    assert trigger.get("state") == "COMPLETED"
    checks["node_red_to_prefect"] = {"passed": True, "flow_run_id": trigger["id"]}
report = {"checked_at": utcnow(), "release": release["run_id"], "checks": checks,
    "data_rows": read_json(ROOT / "reports/data-audit.json")["rows"],
    "resilience": read_json(ROOT / "reports/k8s-resilience.json"),
    "benchmarks": {engine: read_json(ROOT / f"reports/benchmark-{engine}.json") for engine in ["flaml", "h2o", "orange"]},
    "manual_or_external_pending": ["Workflow KNIME dans l'interface", "Appareil mobile physique", "CI distante sur GitHub",
        "Hébergement public, TLS et stockage distant", "HPA avec metrics-server", "Application effective des NetworkPolicies par un CNI"]}
write_json(ROOT / "reports/validation-status.json", report)
print(json.dumps({"release": report["release"], "checks": checks}, indent=2))

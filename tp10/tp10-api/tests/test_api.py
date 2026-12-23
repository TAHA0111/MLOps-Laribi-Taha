import os
from importlib import import_module

import pytest
from fastapi.testclient import TestClient

from appel import BENALI


@pytest.fixture(scope="module")
def client():
    module = "api.main_lent" if os.getenv("TP10_RECHARGER") == "1" else "api.main"
    with TestClient(import_module(module).app) as service:
        yield service


def test_health(client):
    r = client.get("/health")
    assert r.status_code == 200 and r.json()["modele_charge"]


def test_prediction_benali(client):
    r = client.post("/v1/predict", json=BENALI)
    assert r.status_code == 200
    assert r.json()["fraude"] is True
    assert r.json()["probabilite"] == 0.8899
    assert r.json()["version_modele"] == "1.0.0"
    assert r.json()["id_requete"]


def test_montant_negatif(client):
    assert client.post("/v1/predict", json=dict(BENALI, montant=-5)).status_code == 422


def test_champ_manquant(client):
    corps = {champ: valeur for champ, valeur in BENALI.items() if champ != "nuit"}
    assert client.post("/v1/predict", json=corps).status_code == 422


def test_champ_inconnu(client):
    assert client.post("/v1/predict", json=dict(BENALI, pays="MA")).status_code == 422

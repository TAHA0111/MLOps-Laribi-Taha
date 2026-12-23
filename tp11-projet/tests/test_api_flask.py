import os
os.environ.setdefault("API_KEY", "cle-exemple-tp11-a-personnaliser")
os.environ.setdefault("ORIGINES_WEB", "http://localhost:8081,http://localhost:8082")
import pytest
from fastapi.testclient import TestClient
from api.api import main
from web_flask.app import creer_app

BENALI = {"montant": 1800, "anciennete": 30, "freq_24h": 4, "nuit": 1}
ENTETES = {"X-API-Key": os.environ["API_KEY"]}
client = TestClient(main.app)

@pytest.fixture(autouse=True)
def vider_debit():
    main.appels.clear()

def test_benali_et_contrat():
    assert client.get('/health').json() == {"statut": "ok", "modele_charge": True}
    r = client.post('/v1/predict', json=BENALI, headers=ENTETES)
    assert r.status_code == 200
    p = r.json()
    assert p['fraude'] is True and p['probabilite'] == 0.8899
    assert p['version_modele'] == '1.0.0' and len(p['id_requete']) == 8
    assert client.get('/v1/model-info', headers=ENTETES).json()['variables'] == list(BENALI)

@pytest.mark.parametrize('cle', [None, 'cle-perdue'])
def test_cle(cle):
    r = client.post('/v1/predict', json=BENALI, headers={'X-API-Key': cle} if cle else {})
    assert r.status_code == 401

@pytest.mark.parametrize('champ,valeur', [('montant', -5), ('montant', 0), ('montant', 1000001),
    ('anciennete', -1), ('anciennete', 601), ('anciennete', 1.5), ('freq_24h', -1),
    ('freq_24h', 501), ('freq_24h', 1.5), ('nuit', 2), ('inconnu', 1)])
def test_bornes(champ, valeur):
    assert client.post('/v1/predict', json={**BENALI, champ: valeur}, headers=ENTETES).status_code == 422

def test_limite(monkeypatch):
    monkeypatch.setattr(main, 'LIMITE', 1)
    assert client.post('/v1/predict', json=BENALI, headers=ENTETES).status_code == 200
    r = client.post('/v1/predict', json=BENALI, headers=ENTETES)
    assert r.status_code == 429 and int(r.headers['Retry-After']) > 0

@pytest.mark.parametrize('origine,code', [('http://localhost:8081', 200), ('http://localhost:8082', 200), ('http://localhost:9999', 400)])
def test_cors(origine, code):
    r = client.options('/v1/predict', headers={'Origin': origine,
        'Access-Control-Request-Method': 'POST', 'Access-Control-Request-Headers': 'content-type,x-api-key'})
    assert r.status_code == code
    assert (r.headers.get('access-control-allow-origin') == origine) == (code == 200)

def test_flask_versions_sans_api(monkeypatch):
    monkeypatch.delenv('API_KEY', raising=False)
    for validation in (False, True):
        c = creer_app(validation).test_client()
        assert b'0.8899' in c.post('/', data=BENALI).data
        r = c.post('/', data={**BENALI, 'montant': -5})
        assert (b'Valeur hors bornes' in r.data) == validation
        assert (b'0.0011' in r.data) == (not validation)
        assert b'Tous les champs' in c.post('/', data={**BENALI, 'montant': 'abc'}).data
        assert c.post('/', data={}).status_code == 200

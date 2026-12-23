from fastapi.testclient import TestClient

from maroc_connect.api import create_app

KEY = "test-only-key-with-at-least-24-chars"


def test_api_contract_and_authentication(bundle):
    with TestClient(create_app(bundle, KEY)) as client:
        assert client.get("/health").status_code == 200
        assert client.get("/v1/model-info").status_code == 401
        headers = {"X-API-Key": KEY}
        response = client.post("/v1/predict", json={"as_of": bundle["last_quarter"]}, headers=headers)
        assert response.status_code == 200
        result = response.json()
        assert result["model_version"] == bundle["version"]
        assert result["lower"] <= result["subscriptions"] <= result["upper"]
        assert response.headers["x-request-id"] == result["request_id"]
        assert client.post("/v1/predict", json={"as_of": "2030Q1"}, headers=headers).status_code == 409
        assert client.post("/v1/predict", json={"as_of": "2026Q5"}, headers=headers).status_code == 422
        assert client.post("/v1/predict", json={"as_of": bundle["last_quarter"], "extra": True}, headers=headers).status_code == 422
        assert client.get("/metrics", headers=headers).status_code == 200


def test_quota_and_oversize(bundle):
    with TestClient(create_app(bundle, KEY, quota=1)) as client:
        headers = {"X-API-Key": KEY}
        assert client.get("/v1/history", headers=headers).status_code == 200
        assert client.get("/v1/history", headers=headers).status_code == 429
        assert client.post("/v1/predict", content="x" * 5000, headers=headers).status_code == 413


def test_requires_nontrivial_secret(bundle):
    import pytest
    with pytest.raises(RuntimeError, match="API_KEY"):
        with TestClient(create_app(bundle, "short")):
            pass

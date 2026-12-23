import os
import requests

if __name__ == "__main__":
    base = os.getenv("API_BASE", "http://localhost:8000")
    for origine in ["http://localhost:8081", "http://localhost:8082", "http://localhost:9999"]:
        r = requests.options(base + "/v1/predict", timeout=5, headers={
            "Origin": origine, "Access-Control-Request-Method": "POST",
            "Access-Control-Request-Headers": "content-type,x-api-key"})
        ok = r.headers.get("access-control-allow-origin") == origine
        print(f"{origine:24} -> {r.status_code}  {'autorisee' if ok else 'REFUSEE'}")
        assert ok == (not origine.endswith(":9999"))

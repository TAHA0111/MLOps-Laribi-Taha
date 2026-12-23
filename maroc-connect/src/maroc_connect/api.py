from __future__ import annotations

import hmac
import logging
import os
import time
import uuid
from collections import OrderedDict
from contextlib import asynccontextmanager

from fastapi import Depends, FastAPI, Header, HTTPException, Request, Response
from fastapi.middleware.cors import CORSMiddleware
from prometheus_client import CONTENT_TYPE_LATEST, Counter, Histogram, generate_latest
from pydantic import BaseModel, ConfigDict, Field

from maroc_connect.serving import forecast, load_bundle

logger = logging.getLogger("maroc_connect.api")
REQUESTS = Counter("maroc_requests_total", "Requêtes HTTP", ["route", "status"])
DURATION = Histogram("maroc_request_seconds", "Durée des requêtes", ["route"])


class ForecastRequest(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)
    as_of: str = Field(pattern=r"^20\d{2}Q[1-4]$")


class ForecastResponse(BaseModel):
    quarter: str
    subscriptions: int = Field(ge=0)
    lower: int = Field(ge=0)
    upper: int = Field(ge=0)
    interval_note: str
    as_of: str
    model_version: str
    model_kind: str
    unit: str
    source_sha256: str
    request_id: str


def create_app(bundle=None, api_key: str | None = None, quota: int = 120) -> FastAPI:
    secret = api_key if api_key is not None else os.environ.get("API_KEY", "")

    @asynccontextmanager
    async def lifespan(app):
        if len(secret) < 24:
            raise RuntimeError("API_KEY doit contenir au moins 24 caractères.")
        app.state.bundle = bundle if bundle is not None else load_bundle()
        app.state.windows = OrderedDict()
        app.state.redis = None
        if os.environ.get("REDIS_URL"):
            from redis import Redis
            app.state.redis = Redis.from_url(os.environ["REDIS_URL"], socket_timeout=2)
            app.state.redis.ping()
        yield
        if app.state.redis:
            app.state.redis.close()

    docs = os.environ.get("ENABLE_DOCS", "false").lower() == "true"
    app = FastAPI(title="Maroc Connect", version="0.1.0", lifespan=lifespan,
                  docs_url="/docs" if docs else None, redoc_url=None,
                  openapi_url="/openapi.json" if docs else None)
    origins = [s.strip() for s in os.environ.get("CORS_ORIGINS", "").split(",") if s.strip()]
    if origins:
        app.add_middleware(CORSMiddleware, allow_origins=origins, allow_methods=["GET", "POST"],
                           allow_headers=["Content-Type", "X-API-Key"], allow_credentials=False)

    @app.middleware("http")
    async def instrument(request: Request, call_next):
        request.state.request_id = uuid.uuid4().hex
        start = time.perf_counter()
        try:
            length = int(request.headers.get("content-length", "0"))
        except ValueError:
            return Response(status_code=400)
        if length < 0:
            return Response(status_code=400)
        if length > 4096:
            return Response(status_code=413)
        if request.method == "POST":
            body = bytearray()
            async for chunk in request.stream():
                body.extend(chunk)
                if len(body) > 4096:
                    return Response(status_code=413)
            request._body = bytes(body)
        response = await call_next(request)
        route = request.scope.get("route")
        route_name = route.path if route else "unmatched"
        elapsed = time.perf_counter() - start
        REQUESTS.labels(route_name, str(response.status_code)).inc()
        DURATION.labels(route_name).observe(elapsed)
        response.headers["X-Request-ID"] = request.state.request_id
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Cache-Control"] = "no-store"
        logger.info("request_id=%s route=%s status=%s duration_ms=%.2f", request.state.request_id,
                    route_name, response.status_code, elapsed * 1000)
        return response

    def authorize(request: Request, x_api_key: str = Header(default="")):
        if not hmac.compare_digest(x_api_key.encode(), secret.encode()):
            raise HTTPException(401, "Application non autorisée.")
        # Le quota Redis est partagé entre réplicas ; le mode local est seulement une démo.
        import hashlib
        identity = hashlib.sha256(x_api_key.encode()).hexdigest()[:20]
        window = int(time.time() // 60)
        if request.app.state.redis:
            try:
                count = request.app.state.redis.eval(
                    "local n=redis.call('INCR',KEYS[1]); if n==1 then redis.call('EXPIRE',KEYS[1],120) end; return n",
                    1, f"maroc:quota:{identity}:{window}")
            except Exception as exc:
                logger.error("quota_backend_unavailable type=%s", type(exc).__name__)
                raise HTTPException(503, "Contrôle de quota indisponible.") from exc
        else:
            windows = request.app.state.windows
            key = (identity, window)
            count = windows.get(key, 0) + 1
            windows[key] = count
            while len(windows) > 1024:
                windows.popitem(last=False)
        if count > quota:
            raise HTTPException(429, "Quota dépassé.", headers={"Retry-After": "60"})

    @app.get("/health")
    def health():
        return {"status": "alive"}

    @app.get("/ready")
    def ready(request: Request):
        return {"status": "ready", "model_version": request.app.state.bundle["version"]}

    @app.get("/metrics", dependencies=[Depends(authorize)])
    def metrics():
        return Response(generate_latest(), headers={"Content-Type": CONTENT_TYPE_LATEST})

    @app.get("/v1/model-info", dependencies=[Depends(authorize)])
    def model_info(request: Request):
        value = request.app.state.bundle
        return {k: value[k] for k in ["version", "kind", "last_quarter", "trained_at", "metrics", "source_sha256"]}

    @app.get("/v1/history", dependencies=[Depends(authorize)])
    def history(request: Request):
        return request.app.state.bundle["history"]

    @app.post("/v1/predict", response_model=ForecastResponse, dependencies=[Depends(authorize)])
    def predict(payload: ForecastRequest, request: Request):
        value = request.app.state.bundle
        if payload.as_of != value["last_quarter"]:
            raise HTTPException(409, f"Ce modèle utilise l'historique arrêté à {value['last_quarter']}.")
        return {**forecast(value), "request_id": request.state.request_id}

    return app


app = create_app()

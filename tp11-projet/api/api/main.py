"""API TP11 : contrat du TP10, authentification, debit et CORS explicite."""
import logging
import os
import secrets
import time
import uuid
from collections import deque
from math import ceil
from pathlib import Path
from threading import Lock

import joblib
import pandas as pd
from fastapi import Depends, FastAPI, HTTPException, Security
from fastapi.middleware.cors import CORSMiddleware
from fastapi.security import APIKeyHeader
from .schemas import Prediction, Transaction

VERSION_MODELE = "1.0.0"
CLE_API = os.environ["API_KEY"]
LIMITE = int(os.getenv("LIMITE_PAR_MINUTE", "60"))
if not CLE_API or LIMITE < 1:
    raise ValueError("API_KEY requise et LIMITE_PAR_MINUTE positive")
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
journal = logging.getLogger("fraude-api")
modele = joblib.load(Path(__file__).resolve().parents[1] / "models" / "model.pkl")
app = FastAPI(title="API de detection de fraude", version=VERSION_MODELE)
ORIGINES = [o.strip() for o in os.getenv("ORIGINES_WEB", "").split(",") if o.strip()]
if "*" in ORIGINES:
    raise ValueError("ORIGINES_WEB doit contenir des origines explicites")
app.add_middleware(CORSMiddleware, allow_origins=ORIGINES,
                   allow_methods=["GET", "POST"], allow_headers=["Content-Type", "X-API-Key"])
journal.info("origines web autorisees (CORS) : %s", ORIGINES or "AUCUNE")


schema_cle = APIKeyHeader(name="X-API-Key", auto_error=False)
appels = deque()
verrou = Lock()


def verifier_cle(cle: str | None = Security(schema_cle)):
    if not cle or not secrets.compare_digest(cle.encode(), CLE_API.encode()):
        raise HTTPException(status_code=401, detail="cle d'API absente ou invalide")
    return cle


def limiter_debit(cle: str = Depends(verifier_cle)):
    # Une cle valide par instance ; fenetre protegee contre les appels concurrents.
    with verrou:
        maintenant = time.monotonic()
        while appels and maintenant - appels[0] >= 60:
            appels.popleft()
        if len(appels) >= LIMITE:
            raise HTTPException(status_code=429, detail="trop de requetes, reessayez dans une minute",
                                headers={"Retry-After": str(ceil(60 - (maintenant - appels[0])))})
        appels.append(maintenant)


@app.get("/health")
def health():
    return {"statut": "ok", "modele_charge": modele is not None}


@app.get("/v1/model-info", dependencies=[Depends(limiter_debit)])
def model_info():
    return {"version_modele": VERSION_MODELE, "variables": list(modele.feature_names_in_)}


@app.post("/v1/predict", response_model=Prediction, dependencies=[Depends(limiter_debit)])
def predict(t: Transaction):
    debut = time.perf_counter()
    donnees = pd.DataFrame([t.model_dump()], columns=list(modele.feature_names_in_))
    p = float(modele.predict_proba(donnees)[0, 1])
    rid = uuid.uuid4().hex[:8]
    journal.info("prediction id=%s version=%s proba=%.4f duree_ms=%.1f",
                 rid, VERSION_MODELE, p, (time.perf_counter() - debut) * 1000)
    return Prediction(fraude=p > 0.5, probabilite=round(p, 4),
                      version_modele=VERSION_MODELE, id_requete=rid)

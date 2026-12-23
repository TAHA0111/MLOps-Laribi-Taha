import os
import secrets
import time
from collections import deque
from math import ceil
from threading import Lock

from fastapi import Depends, HTTPException, Security
from fastapi.exceptions import RequestValidationError
from fastapi.responses import JSONResponse
from fastapi.security import APIKeyHeader

from api.application import creer_application

CLE_API = os.environ["API_KEY"]
LIMITE = int(os.getenv("LIMITE_PAR_MINUTE", "60"))
if not CLE_API or LIMITE < 1:
    raise ValueError("API_KEY doit etre renseignee et LIMITE_PAR_MINUTE doit etre positive")

schema_cle = APIKeyHeader(name="X-API-Key", auto_error=False)
appels = deque()
verrou = Lock()


def verifier_cle(cle: str | None = Security(schema_cle)):
    if not cle or not secrets.compare_digest(cle.encode(), CLE_API.encode()):
        raise HTTPException(status_code=401, detail="Cle d'API absente ou invalide")


def limiter_debit(_=Depends(verifier_cle)):
    # Un secret par instance. Chaque worker maintient sa propre fenetre.
    with verrou:
        maintenant = time.monotonic()
        while appels and maintenant - appels[0] >= 60:
            appels.popleft()
        if len(appels) >= LIMITE:
            attente = ceil(60 - (maintenant - appels[0]))
            raise HTTPException(
                status_code=429, detail="Trop de requetes",
                headers={"Retry-After": str(attente)},
            )
        appels.append(maintenant)


app = creer_application(protection=Depends(limiter_debit))


@app.exception_handler(RequestValidationError)
async def erreur_validation(_, erreur):
    # Le client recoit le champ et la raison, sans copie de la valeur envoyee.
    details = [{"loc": e["loc"], "type": e["type"], "msg": e["msg"]} for e in erreur.errors()]
    return JSONResponse(status_code=422, content={"detail": details})

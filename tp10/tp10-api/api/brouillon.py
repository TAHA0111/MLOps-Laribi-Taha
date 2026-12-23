"""API volontairement vulnerable, reservee aux experiences sur 127.0.0.1."""

import logging
import os

from fastapi import FastAPI, Header, HTTPException

from api.commun import charger_modele, score

app = FastAPI(title="Brouillon vulnerable", debug=os.getenv("BROUILLON_DEBUG", "1") == "1")
modele = charger_modele()
journal = logging.getLogger("brouillon")
CLE_API = "admin"  # Faille 2 et 3 : cle faible et en dur.


@app.post("/v1/predict")
def predict(donnees: dict, x_api_key: str | None = Header(None)):
    # Faille 4 : aucun schema de transaction. Faille 5 : aucun quota.
    if x_api_key != CLE_API:
        raise HTTPException(status_code=401, detail="Cle invalide")
    journal.info("cle=%s donnees=%s", x_api_key, donnees)  # Faille 8.
    return score(modele, donnees)


# Faille 1 : demarrage en HTTP. Faille 6 : debug actif par defaut.
# Faille 7 : simulee separement par Dockerfile.mauvais.

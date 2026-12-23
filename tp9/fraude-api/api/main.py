import socket
from pathlib import Path

import joblib
import pandas as pd
from fastapi import FastAPI
from pydantic import BaseModel

VERSION = "1.0"
HOTE = socket.gethostname()
modele = joblib.load(Path(__file__).resolve().parents[1] / "models" / "model.pkl")

app = FastAPI(title="API de detection de fraude")


class Transaction(BaseModel):
    montant: float
    anciennete: int
    freq_24h: int
    nuit: int


@app.get("/health")
def health():
    return {"statut": "ok", "version": VERSION, "hote": HOTE}


@app.post("/predict")
def predict(transaction: Transaction):
    donnees = pd.DataFrame([transaction.model_dump()])
    probabilite = float(modele.predict_proba(donnees)[0, 1])
    return {
        "fraude": probabilite > 0.5,
        "probabilite": round(probabilite, 4),
        "version": VERSION,
        "hote": HOTE,
    }

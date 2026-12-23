import logging
import time
from pathlib import Path
from uuid import uuid4

import joblib
import pandas as pd
from pydantic import BaseModel, ConfigDict, Field

VERSION_MODELE = "1.0.0"
VARIABLES = ["montant", "anciennete", "freq_24h", "nuit"]
MODELE = Path(__file__).resolve().parents[1] / "models" / "model.pkl"
logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
journal = logging.getLogger("fraude-api")


class TransactionSimple(BaseModel):
    montant: float
    anciennete: int
    freq_24h: int
    nuit: int


class Transaction(TransactionSimple):
    model_config = ConfigDict(extra="forbid", allow_inf_nan=False, strict=True)
    montant: float = Field(gt=0, le=1_000_000, description="Montant en MAD")
    anciennete: int = Field(ge=0, le=600, description="Anciennete du compte en mois")
    freq_24h: int = Field(ge=0, le=500, description="Operations en 24 heures")
    nuit: int = Field(ge=0, le=1, description="1 si l'operation a lieu la nuit")


class Prediction(BaseModel):
    fraude: bool
    probabilite: float = Field(ge=0, le=1)
    version_modele: str
    id_requete: str


def charger_modele():
    return joblib.load(MODELE)


def score(modele, donnees):
    X = pd.DataFrame([donnees])[VARIABLES]
    p = float(modele.predict_proba(X)[0, 1])
    return {"fraude": p > 0.5, "probabilite": round(p, 4)}


def predire(transaction, obtenir_modele):
    debut = time.perf_counter()
    resultat = score(obtenir_modele(), transaction.model_dump())
    identifiant = uuid4().hex[:8]
    duree = (time.perf_counter() - debut) * 1000
    journal.info("prediction id=%s version=%s proba=%.4f duree_ms=%.1f",
                 identifiant, VERSION_MODELE, resultat["probabilite"], duree)
    return Prediction(**resultat, version_modele=VERSION_MODELE, id_requete=identifiant)

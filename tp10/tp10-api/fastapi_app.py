from fastapi import FastAPI

from api.commun import TransactionSimple, charger_modele, score

app = FastAPI(title="API de detection de fraude")
modele = charger_modele()


@app.get("/health")
def health():
    return {"statut": "ok"}


@app.post("/predict")
def predict(transaction: TransactionSimple):
    return score(modele, transaction.model_dump())

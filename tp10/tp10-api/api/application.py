from fastapi import FastAPI

from api.commun import VERSION_MODELE, Prediction, Transaction, charger_modele, predire


def creer_application(*, recharger=False, protection=None):
    modele = charger_modele()
    app = FastAPI(title="API de detection de fraude", version=VERSION_MODELE)
    dependances = [protection] if protection is not None else []

    @app.get("/health")
    def health():
        return {"statut": "ok", "modele_charge": modele is not None}

    @app.get("/v1/model-info", dependencies=dependances)
    def model_info():
        return {"version_modele": VERSION_MODELE, "variables": list(modele.feature_names_in_)}

    def obtenir_modele():
        return modele

    modele_pour_prediction = charger_modele if recharger else obtenir_modele

    @app.post("/v1/predict", response_model=Prediction, dependencies=dependances)
    def predict(transaction: Transaction):
        return predire(transaction, modele_pour_prediction)

    return app

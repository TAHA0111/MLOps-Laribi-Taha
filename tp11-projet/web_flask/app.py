"""Version 2 : validation avant la prediction, modele charge dans Flask."""
from pathlib import Path
import joblib
import pandas as pd
from flask import Flask, render_template, request
from pydantic import ValidationError
from api.api.schemas import Transaction

CHAMPS = ["montant", "anciennete", "freq_24h", "nuit"]
BENALI = {"montant": 1800, "anciennete": 30, "freq_24h": 4, "nuit": 1}


def creer_app(validation=True):
    app = Flask(__name__)
    modele = joblib.load(Path(__file__).resolve().parents[1] / "api/models/model.pkl")

    @app.route("/", methods=["GET", "POST"])
    def verifier():
        resultat = erreur = None
        valeurs = request.form if request.method == "POST" else BENALI
        if request.method == "POST":
            try:
                donnees = {c: float(request.form[c]) for c in CHAMPS}
                if validation:
                    donnees = Transaction(**donnees).model_dump()
                p = float(modele.predict_proba(pd.DataFrame([donnees], columns=CHAMPS))[0, 1])
                resultat = {"fraude": p > 0.5, "probabilite": round(p, 4)}
            except ValidationError as e:
                erreur = "Valeur hors bornes ou entier attendu : " + ", ".join(str(x["loc"][0]) for x in e.errors())
            except (ValueError, KeyError):
                erreur = "Tous les champs doivent etre des nombres."
        return render_template("verifier.html", valeurs=valeurs, resultat=resultat,
                               erreur=erreur, version="v2 - validation" if validation else "v1 - demonstration")
    return app


app = creer_app()

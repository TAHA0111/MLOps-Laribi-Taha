from flask import Flask, jsonify, request

from api.commun import charger_modele, score

app = Flask(__name__)
modele = charger_modele()


@app.get("/health")
def health():
    return jsonify(statut="ok")


@app.post("/predict")
def predict():
    return jsonify(score(modele, request.get_json()))

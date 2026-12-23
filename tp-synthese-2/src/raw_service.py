"""Adaptateur optionnel : entrees brutes -> preparation commune -> modele alias.

Lancer : uvicorn src.raw_service:app --port 8200 --host 127.0.0.1
Les neuf caracteristiques ne sont pas reconstruites dans le code de l'API.
"""
import json
from functools import lru_cache
import mlflow
import mlflow.sklearn
import pandas as pd
from fastapi import FastAPI, HTTPException
from mlflow.tracking import MlflowClient
from .common import config, setup_tracking
from .prepare import prepare_features

app=FastAPI(title='Remboursement - entree brute')

@lru_cache(maxsize=4)
def assets(version):
    model=mlflow.sklearn.load_model(f'models:/remboursement-rf/{version}')
    registered=MlflowClient().get_model_version('remboursement-rf',version)
    path=mlflow.artifacts.download_artifacts(run_id=registered.run_id,artifact_path='preparation/dci_counts.json')
    with open(path,encoding='utf-8') as stream: counts=json.load(stream)
    return model,counts

@app.post('/predict-raw')
def predict(records:list[dict]):
    setup_tracking()
    version=MlflowClient().get_model_version_by_alias('remboursement-rf','production').version
    model,counts=assets(version)
    try: frame=prepare_features(pd.DataFrame(records),dci_counts=counts)
    except (KeyError,TypeError,ValueError) as exc: raise HTTPException(status_code=422,detail=str(exc)) from exc
    return {'version':version,'predictions':model.predict(frame).tolist(),'probabilites':model.predict_proba(frame)[:,1].tolist()}

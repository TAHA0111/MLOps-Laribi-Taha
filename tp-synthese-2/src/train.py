"""Entrainement, journalisation MLflow, sauvegarde du candidat."""
import joblib
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from mlflow.models import infer_signature
import mlflow.sklearn
from .common import ROOT, FEATURES, config, seed, dump, setup_tracking

def estimator(kind=None, depth=None):
    c = config()['modele']
    kind = kind or c['algorithme']
    if kind == 'rf':
        return RandomForestClassifier(n_estimators=c['n_estimators'], max_depth=depth or c['max_depth'], random_state=seed(), n_jobs=c['n_jobs'])
    if kind == 'logistic':
        return make_pipeline(StandardScaler(), LogisticRegression(max_iter=c['logistic_max_iter'], C=c['logistic_C'], random_state=seed()))
    raise ValueError('Algorithme inconnu : ' + kind)

def fit_log(x, y, kind=None, depth=None, version=None, dci_counts=None):
    c = config()
    mlflow = setup_tracking()
    model = estimator(kind, depth).fit(x[FEATURES], y)
    with mlflow.start_run(run_name=f"{kind or c['modele']['algorithme']}-profondeur-{depth or c['modele']['max_depth']}-{version or 'pipeline'}") as run:
        mlflow.log_params({'graine': seed(), 'algorithme': kind or c['modele']['algorithme'],
                          'max_depth': depth or c['modele']['max_depth'], 'n_estimators': c['modele']['n_estimators'],
                          'donnees_version': version or 'pipeline', 'seuil_f1': c['qualite']['seuil_f1']})
        if dci_counts is not None:
            mlflow.log_dict(dci_counts, 'preparation/dci_counts.json')
        elif (ROOT / 'data/prepare/dci_counts.json').exists():
            mlflow.log_artifact(str(ROOT / 'data/prepare/dci_counts.json'), 'preparation')
        mlflow.log_dict({'variables':FEATURES, 'source_unique':'src.prepare.prepare_features'}, 'preparation/schema.json')
        # La structure Tree provient exclusivement de notre fit local.
        info = mlflow.sklearn.log_model(model, name='modele', signature=infer_signature(x[FEATURES], model.predict(x[FEATURES])), input_example=x[FEATURES].head(2), skops_trusted_types=['sklearn.tree._tree.Tree'])
        return model, {'run_id': run.info.run_id, 'model_uri': info.model_uri}

def run():
    frame = pd.read_csv(ROOT / 'data/prepare/train.csv', index_col='ligne_source')
    model, info = fit_log(frame[FEATURES], frame['non_rembourse'])
    (ROOT / 'models').mkdir(exist_ok=True)
    joblib.dump(model, ROOT / 'models/candidat.joblib')
    return dump('reports/pipeline/entrainement.json', info)

if __name__ == '__main__':
    print(run())

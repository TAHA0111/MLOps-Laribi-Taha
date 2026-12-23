"""Metriques de la classe 1 et barriere qualite lue dans params.yaml."""
import joblib
import pandas as pd
from sklearn.metrics import f1_score, precision_score, recall_score, roc_auc_score, confusion_matrix
from .common import ROOT, FEATURES, config, dump, load, setup_tracking

def metrics(model, x, y):
    pred = model.predict(x)
    return {'f1': float(f1_score(y, pred, zero_division=0)), 'precision': float(precision_score(y, pred, zero_division=0)),
            'rappel': float(recall_score(y, pred, zero_division=0)), 'auc': float(roc_auc_score(y, model.predict_proba(x)[:, 1])),
            'matrice_confusion': confusion_matrix(y, pred, labels=[0, 1]).tolist()}

def quality_gate(scores):
    threshold = config()['qualite']['seuil_f1']
    if scores['f1'] < threshold:
        raise ValueError(f"Qualite refusee : F1={scores['f1']:.6f} < seuil={threshold:.2f}. Aucun enregistrement au registre.")
    return True

def run():
    frame = pd.read_csv(ROOT / 'data/prepare/test.csv', index_col='ligne_source')
    model = joblib.load(ROOT / 'models/candidat.joblib')
    scores = metrics(model, frame[FEATURES], frame['non_rembourse'])
    dump('reports/pipeline/metriques.json', scores)
    info = load('reports/pipeline/entrainement.json')
    mlflow = setup_tracking()
    with mlflow.start_run(run_id=info['run_id']):
        mlflow.log_metrics({k: v for k,v in scores.items() if isinstance(v, (int, float))})
        mlflow.log_dict(scores, 'evaluation/metriques.json')
        mlflow.set_tag('qualite_acceptee', scores['f1'] >= config()['qualite']['seuil_f1'])
    quality_gate(scores)
    return scores

if __name__ == '__main__':
    print(run())

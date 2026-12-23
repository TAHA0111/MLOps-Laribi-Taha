"""Recreer la foret du TP3 sans modifier les anciens TP."""
import hashlib
import json
import platform
from pathlib import Path
import joblib
import pandas as pd
import sklearn
from sklearn.ensemble import RandomForestClassifier
from sklearn.metrics import f1_score, precision_score, recall_score
from sklearn.model_selection import train_test_split

df = pd.read_csv('data/transactions.csv')
X, y = df.drop(columns='fraude'), df.fraude
Xtr, Xte, ytr, yte = train_test_split(X, y, test_size=.25, random_state=42)
m = RandomForestClassifier(n_estimators=300, max_depth=12, random_state=42).fit(Xtr, ytr)
joblib.dump(m, 'models/model.pkl')
pred = m.predict(Xte)
metrics = dict(f1=f1_score(yte, pred), precision=precision_score(yte, pred),
               rappel=recall_score(yte, pred), n_train=len(Xtr), n_test=len(Xte),
               taux_fraude=float(y.mean()), python=platform.python_version(), sklearn=sklearn.__version__,
               data_sha256=hashlib.sha256(Path('data/transactions.csv').read_bytes()).hexdigest(),
               model_sha256=hashlib.sha256(Path('models/model.pkl').read_bytes()).hexdigest())
Path('reports/metrics.json').write_text(json.dumps(metrics, indent=2), encoding='utf-8')
print(json.dumps(metrics, indent=2))

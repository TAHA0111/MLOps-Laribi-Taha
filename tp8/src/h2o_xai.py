import h2o, pandas as pd
import matplotlib; matplotlib.use('Agg')
import matplotlib.pyplot as plt
from h2o.automl import H2OAutoML
from sklearn.model_selection import train_test_split
h2o.init(url='http://127.0.0.1:55000')  # port disponible sur ce poste Windows
df = pd.read_csv('data/transactions.csv')
tr, te = train_test_split(df, test_size=0.25, random_state=42)
htr, hte = h2o.H2OFrame(tr), h2o.H2OFrame(te)
for f in (htr, hte): f['fraude'] = f['fraude'].asfactor()

import sys
if len(sys.argv)>1:
    aml = h2o.automl.get_automl(sys.argv[1])
else:
    aml = H2OAutoML(max_models=10, seed=42, exclude_algos=['DeepLearning'], sort_metric='AUC')
    aml.train(y='fraude', training_frame=htr)
try:
    xgb = aml.get_best_model(algorithm='xgboost')
except (ValueError, IndexError):
    xgb = None
if xgb is None:
    print('ADAPTATION WINDOWS: XGBoost natif indisponible; meilleur GBM de la meme recherche.')
    xgb = aml.get_best_model(algorithm='gbm')
if xgb is None:
    raise RuntimeError('Aucun modele a arbres compatible avec les contributions SHAP')
print('modele explique :', xgb.model_id)
print(xgb.varimp(use_pandas=True)[['variable', 'scaled_importance']].round(3).to_string(index=False))
cas = h2o.H2OFrame(pd.DataFrame([{'montant': 1800.0, 'anciennete': 30, 'freq_24h': 4, 'nuit': 1}]))
contrib = xgb.predict_contributions(cas).as_data_frame().round(3)   # SHAP, en log-cote
print('Mme Benali (log-cote) :', contrib.iloc[0].to_dict())
print('P(fraude) =', round(xgb.predict(cas).as_data_frame()['p1'][0], 3))
import shap                                       # graphique SHAP depuis les contributions H2O
c = xgb.predict_contributions(hte.drop('fraude')).as_data_frame()
X = te.drop(columns='fraude')
e = shap.Explanation(values=c[X.columns].values, base_values=c['BiasTerm'].values, data=X.values,
                     feature_names=list(X.columns))
shap.plots.beeswarm(e, show=False); plt.savefig('reports/h2o_shap.png', dpi=110, bbox_inches='tight')
print('graphique ecrit')

import json, numpy as np
from pathlib import Path
raw = xgb.predict_contributions(cas).as_data_frame().iloc[0].to_dict()
prob = float(xgb.predict(cas).as_data_frame()['p1'][0])
assert abs(float(1/(1+np.exp(-sum(raw.values())))) - prob) < 1e-5
Path('reports/h2o.json').write_text(json.dumps(dict(model_id=xgb.model_id,
    algorithm=xgb.algo, prediction=prob, contributions=raw), indent=2))
aml.leaderboard.as_data_frame().to_csv('reports/h2o_leaderboard.csv', index=False)
xgb.varimp(use_pandas=True).to_csv('reports/h2o_importances.csv', index=False)
h2o.save_model(xgb, path=str(Path('models').resolve()), force=True)

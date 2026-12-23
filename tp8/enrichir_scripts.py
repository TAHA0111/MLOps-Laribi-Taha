"""Ajouter des sorties structurees aux exemples de l'enonce."""
from pathlib import Path

base = Path(__file__).resolve().parent/'src'
extras = {
'xai_importance': """
t.to_csv('reports/importances.csv')
""",
'xai_local': """
import json
from pathlib import Path
assert abs(float(e.base_values + e.values.sum()) - float(m.predict_proba(CAS)[0, 1])) < 1e-6
Path('reports/shap_local.json').write_text(json.dumps(dict(base=float(e.base_values),
    prediction=float(m.predict_proba(CAS)[0, 1]), contributions=dict(zip(CAS.columns, map(float,e.values)))), indent=2))
""",
'xai_global': """
imp.sort_values(ascending=False).to_csv('reports/shap_global.csv', header=['importance_moyenne_absolue'])
""",
'fuite': """
pd.Series(r.importances_mean, index=X.columns).sort_values(ascending=False).to_csv('reports/fuite_importances.csv')
""",
'equite': """
mf.by_group.to_csv('reports/equite.csv')
mf.difference().to_json('reports/equite_ecarts.json', indent=2)
yte.groupby(groupe).mean().to_json('reports/equite_prevalence.json', indent=2)
""",
'ebm_monotonie': """
import json
from pathlib import Path
Path('reports/ebm.json').write_text(json.dumps(dict(f1=float(f1_score(yte, ebm.predict(Xte))),
    prediction=float(ebm.predict_proba(CAS)[0,1]), intercept=float(ebm.intercept_[0]),
    contributions=dict(zip(loc['names'],map(float,loc['scores'])))), indent=2))
""",
}
for name, extra in extras.items():
    p = base/f'{name}.py'
    code = p.read_text(encoding='utf-8')
    if '# Sorties structurees' not in code:
        p.write_text(code+'\n# Sorties structurees\n'+extra, encoding='utf-8')
p = base/'ebm_monotonie.py'
p.write_text(p.read_text(encoding='utf-8').replace('interactions=0, random_state=42','interactions=0, random_state=42, n_jobs=4'),encoding='utf-8')

# LIME: garder les noms de colonnes pour eviter des centaines d'avertissements.
p=base/'xai_lime.py'
code=p.read_text(encoding='utf-8')
code=code.replace('from lime.lime_tabular import LimeTabularExplainer',
'''import pandas as pd
from lime.lime_tabular import LimeTabularExplainer''')
code=code.replace("ex0 = LimeTabularExplainer", "predict_fn = lambda a: m.predict_proba(pd.DataFrame(a, columns=X.columns))\nrows = []\nex0 = LimeTabularExplainer")
code=code.replace('CAS.values[0], m.predict_proba','CAS.values[0], predict_fn')
code=code.replace("        print(f'graine", "        rows.append(dict(voisins=n, graine=graine, **dict(zip(X.columns, w))))\n        print(f'graine")
code += "\npd.DataFrame(rows).to_csv('reports/lime_stabilite.csv', index=False)\n"
p.write_text(code,encoding='utf-8')

"""Garde d'explicabilite : variables autorisees et importance des ajouts."""
from sklearn.inspection import permutation_importance
from .common import FEATURES, config, seed

def explainability_gate(model, x, y):
    c=config()
    unknown=[name for name in x.columns if name not in FEATURES]
    if unknown:
        name=unknown[0]
        raise ValueError(f"Explicabilite refusee : variable hors schema autorise {name}. Une variable issue d'une decision administrative ou de la cible est interdite.")
    result=permutation_importance(model,x,y,n_repeats=c['explications']['repetitions_permutation'],
                                  scoring='f1',random_state=seed(),n_jobs=c['modele']['n_jobs'])
    ranking=sorted([{'variable':name,'importance_f1':float(mean)} for name,mean in zip(x.columns,result.importances_mean)],key=lambda r:r['importance_f1'],reverse=True)
    unknown=[r for r in ranking if r['variable'] not in FEATURES]
    if unknown:
        strongest=unknown[0]
        raise ValueError(f"Explicabilite refusee : variable hors schema autorise {strongest['variable']}, importance permutation={strongest['importance_f1']:.6f}. Une variable issue d'une decision administrative ou de la cible est interdite ; seuil d'alerte importance={c['qualite']['seuil_importance_suspecte']:.2f}.")
    return {'schema_valide':True,'classement':ranking,'avertissement':'Les variables autorisees ne garantissent pas absence de fuite : PRIX_BR doit aussi etre audite (F9).'}

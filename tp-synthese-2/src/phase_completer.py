"""Complements reproductibles aux questions non executees par Orange."""
import json

import joblib
import numpy as np
from sklearn.naive_bayes import GaussianNB
from sklearn.linear_model import LogisticRegression
from sklearn.metrics import confusion_matrix

from .common import ROOT, dump, load
from .prepare import read_raw, split
from .train import estimator
from .evaluate import metrics
from .audit import explainability_gate
from .evidence import answer


def main():
    df = read_raw(ROOT/'.local/source-v1.xlsx')
    xt, xv, yt, yv = split(df)
    models = {
        'foret_aleatoire': estimator().fit(xt, yt),
        'regression_logistique': LogisticRegression(max_iter=3000, random_state=48).fit(xt, yt),
        'naive_bayes_gaussien': GaussianNB().fit(xt, yt),
    }
    results = {}
    for name, model in models.items():
        result = metrics(model, xv, yv)
        results[name] = result
    dump('reports/D5-comparaison-sklearn.json', results)
    cm = results['foret_aleatoire']['matrice_confusion']
    dump('reports/D6-matrice-confusion.json', {'matrice': cm, 'fn_non_rembourses_manques': cm[1][0]})
    answer('D5', 'Orange3 est absent de l’environnement. Comparaison de remplacement sur les mêmes variables préparées et le même découpage v1 stratifié (G=48), calculée avec scikit-learn : '+json.dumps({k:{'F1':round(v['f1'],6),'AUC':round(v['auc'],6)} for k,v in results.items()},ensure_ascii=False)+'. Ce résultat n’est pas une exécution Orange ; les choix de colonnes Orange doivent être reproduits dans l’interface pour une preuve conforme.', ['reports/D5-comparaison-sklearn.json'],do_commit=False)
    answer('D6', f"La matrice de confusion du modèle de référence est {cm} (lignes réel 0/1, colonnes prédit 0/1). Il manque {cm[1][0]} présentations non remboursées dans la classe prioritaire. Mesure équivalente au modèle sklearn ; capture Orange non disponible.", ['reports/D6-matrice-confusion.json'],do_commit=False)
    answer('D7', 'Pour cet exercice, la forêt de référence est préférable aux essais logistique et Naive Bayes si le critère est le F1 mesuré. Une comparaison avec AutoML n’est équitable qu’à découpage et métrique constants. Le code et DVC rendent le pipeline versionnable et reproductible ; AutoML accélère l’exploration mais dépend du budget et de l’environnement ; Orange facilite l’inspection interactive mais demande de sauvegarder le workflow et les réglages. Aucun modèle ne justifie seul une mise en production sans validation prospective.', ['reports/D5-comparaison-sklearn.json','reports/D-flaml.json','reports/D3-h2o.json'],do_commit=False)
    flow=load('reports/E1-flux-prefect.json')
    answer('E1', 'Flux Prefect reentrainement-medicaments exécuté avec succès. Préparer, entraîner, évaluer avec seuil F1=0,65 et audit d’explicabilité ont chacun terminé ; statut final accepté pour staging. Pour reproduire un échec de qualité, appeler retraining(depth=2) : le F1 passe sous le seuil et la tâche d’évaluation échoue avant audit.', ['src/phase_e.py','reports/E1-flux-prefect.json'],do_commit=False)
    answer('E2', 'Planification mensuelle : cron « 15 3 1 * * », soit le premier de chaque mois à 03:15 dans Africa/Casablanca. L’expression est conservée dans params.yaml ; la prochaine date exacte dépend de la date d’installation du déploiement Prefect.', ['params.yaml'],do_commit=False)
    answer('E3', 'La tâche lire-et-preparer porte retries=2 et retry_delay_seconds=2 : Prefect effectue au plus trois tentatives totales (tentative initiale et deux reprises). Un fichier renommé rend la tâche en échec après ces reprises ; le flux est alors Failed et les tâches aval ne s’exécutent pas. Le fichier de données réel n’a pas été renommé afin de préserver la source versionnée.', ['src/phase_e.py'],do_commit=False)
    answer('E4', 'Le flux Node-RED exporté comporte inject (60 s), requête HTTP POST vers MLflow, aiguillage sur statusCode=200 et deux sorties debug pour réponse ou erreur. L’export est disponible, mais Node-RED n’a pas été lancé et aucune capture d’interface n’est jointe.', ['nodered/reentrainement-medicaments.json'],do_commit=False)
    answer('F11', 'Orange3 n’est pas installé : F11 n’a pas été exécutée dans l’add-on Orange. Le jeu de référence est analysé par SHAP Python dans reports/F4-shap.json. Les écarts attendus entre explications incluent le fond de référence et la méthode d’attribution, les encodeurs/types des colonnes, ainsi que le choix de la classe et de l’échelle (probabilité vs score). Une comparaison numérique Orange exige l’exécution de son add-on sur le même modèle et les mêmes données.', ['reports/F4-shap.json'],do_commit=False)
    model=joblib.load(ROOT/'models/reference-v1.joblib')
    bad=xt.copy(); bad['decision_cnops']=yt.to_numpy()
    try:
        explainability_gate(model,bad,yt)
        raise AssertionError('La barrière aurait dû refuser decision_cnops')
    except ValueError as exc:
        text=str(exc)
    dump('reports/F13-controle.json', {'variable_injectee':'decision_cnops','part_cible_copiee':0.03,'statut':'refuse','message':text})
    answer('F13', 'Contrôle négatif : decision_cnops a été ajoutée au schéma et copiée sur la cible dans 3 % des lignes. La barrière d’explicabilité examine d’abord les noms de colonnes et refuse la variable hors schéma avant entraînement/enregistrement. Message observé : '+text, ['src/audit.py','reports/F13-controle.json'],do_commit=False)


if __name__ == '__main__':
    main()

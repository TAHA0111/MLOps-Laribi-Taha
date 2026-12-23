import json, mlflow
mlflow.set_tracking_uri('http://127.0.0.1:5000')
mlflow.set_experiment('tp8-explicabilite')
with mlflow.start_run(run_name='xai-foret-v1'):
    for f in ['shap_global.png', 'shap_benali.png', 'shap_montant.png', 'pdp_ice.png', 'monotonie.png']:
        mlflow.log_artifact('reports/' + f, artifact_path='explications')
    mlflow.log_metrics({'f1': json.load(open('reports/metrics.json'))['f1'],
                        'ecart_fausses_alertes': json.load(open('reports/equite_ecarts.json'))['fausses_alertes']})
    mlflow.log_artifact('MODEL_CARD.md')
    mlflow.set_tag('revue', 'a valider par le metier')
    mlflow.log_artifact('reports/metrics.json', artifact_path='reproductibilite')
    mlflow.log_artifact('requirements-lock.txt', artifact_path='reproductibilite')
    mlflow.log_artifact('requirements-services-lock.txt', artifact_path='reproductibilite')
    mlflow.log_artifact('models/model.pkl', artifact_path='modele')
    mlflow.log_artifact('data/benali.csv', artifact_path='decision_benali')
    mlflow.log_artifact('reports/shap_local.json', artifact_path='decision_benali')
    for f in ['lime_stabilite.csv', 'equite.csv', 'contrefactuels.json']:
        mlflow.log_artifact('reports/' + f, artifact_path='explications')
    with open('reports/mlflow_run_id.txt', 'w') as f:
        f.write(mlflow.active_run().info.run_id)
print('explications et fiche modele journalisees')

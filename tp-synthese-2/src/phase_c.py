"""Comparaison MLflow, registre, alias et vrais appels HTTP."""
import statistics
import sys
import time
import joblib
import mlflow
import mlflow.sklearn
import pandas as pd
import requests
from mlflow.tracking import MlflowClient
from .common import ROOT, FEATURES, config, dump, load, setup_tracking
from .prepare import read_raw, split, prepare_features
from .train import fit_log
from .evaluate import metrics, quality_gate
from .evidence import answer, command
from .services import main as start_service

def experiment(df, kind, depth, version):
    xt,xv,yt,yv = split(df)
    counts=df['DCI1'].fillna('<DCI_MANQUANTE>').astype(str).value_counts().to_dict()
    model,info=fit_log(xt,yt,kind,depth,version,dci_counts=counts)
    scores=metrics(model,xv,yv)
    with mlflow.start_run(run_id=info['run_id']):
        mlflow.log_metrics({k:v for k,v in scores.items() if isinstance(v,(int,float))})
        mlflow.log_dict(scores,'evaluation/metriques.json')
        mlflow.set_tag('qualite_acceptee',scores['f1'] >= config()['qualite']['seuil_f1'])
    return model,{**info, **scores,'algorithme':kind,'profondeur':depth,'donnees_version':version}

def personal(df):
    selected=load('reports/medicament-personnel.json')
    matches=df['CODE'].astype(str).eq(selected['code'])
    assert matches.sum()==1
    return prepare_features(df).loc[matches]

def payload(frame):
    return {'dataframe_split':{'columns':list(frame.columns),'data':frame.values.tolist()}}

def invoke(port,frame):
    response=requests.post(f'http://127.0.0.1:{port}/invocations',json=payload(frame),timeout=90)
    try: body=response.json()
    except ValueError: body=response.text
    return {'code_http':response.status_code,'reponse':body,'requete':payload(frame)}

def run():
    c=config(); setup_tracking()
    v1=read_raw(ROOT/'.local/source-v1.xlsx'); v2=read_raw()
    experiments=[]; reference_v2=None
    for kind,depth in [('rf',8),('rf',12),('rf',16),('logistic',12)]:
        model,info=experiment(v2,kind,depth,'v2')
        experiments.append(info)
        if kind=='rf' and depth==12:
            reference_v2=(model,info)
    dump('reports/C1-experiences.json',experiments)
    pd.DataFrame([{k:v for k,v in row.items() if k!='matrice_confusion'} for row in experiments]).to_csv(ROOT/'reports/C1-experiences.csv',index=False)
    answer('C1','Quatre executions sur la v2, avec exactement le meme decoupage stratifie : '+str([{'modele':r['algorithme'],'profondeur':r['profondeur'],'F1':round(r['f1'],6),'precision':round(r['precision'],6),'rappel':round(r['rappel'],6)} for r in experiments])+'. Les identifiants MLflow et les matrices de confusion sont conserves.', ['reports/C1-experiences.csv','reports/C1-experiences.json'])
    rf=[r for r in experiments if r['algorithme']=='rf']
    spread=max(r['f1'] for r in rf)-min(r['f1'] for r in rf)
    logistic=next(r for r in experiments if r['algorithme']=='logistic')
    gap=reference_v2[1]['f1']-logistic['f1']
    answer('C2',f"Parmi les forets essayees, l'amplitude due a max_depth est {spread:.6f} F1 ; l'ecart foret de reference / regression logistique est {gap:+.6f}. Dans MLflow, la vue de comparaison en coordonnees paralleles (algorithme, max_depth, F1) et le graphique de dispersion max_depth/F1 permettent de comparer ces variations. Les autres reglages et la graine sont fixes ; cette observation reste limitee aux essais realises.", ['reports/C1-experiences.csv'])
    model_v1,info_v1=experiment(v1,'rf',c['modele']['max_depth'],'v1')
    model_v2,info_v2=reference_v2
    joblib.dump(model_v1,ROOT/'models/reference-v1.joblib'); joblib.dump(model_v2,ROOT/'models/reference-v2.joblib')
    signature=mlflow.models.get_model_info(info_v1['model_uri']).signature
    dump('reports/C3-signature.json',signature.to_dict())
    answer('C3','La signature comporte neuf entrees nommees, dans l\'ordre impose. ppv est double et generique est long (entier 64 bits). Elle impose les colonnes et types attendus au service : une variable requise absente est refusee. Elle ne verifie ni la signification metier ni la coherence des variables derivees.', ['reports/C3-signature.json'])
    client=MlflowClient()
    for model,info in [(model_v1,info_v1),(model_v2,info_v2)]:
        quality_gate(info)
        existing=[v for v in client.search_model_versions(f"name='{c['mlflow']['modele_rf']}'")
                  if v.tags.get('donnees') == info['donnees_version']]
        if existing:
            version=sorted(existing,key=lambda v:int(v.version))[0]
        else:
            version=mlflow.register_model(info['model_uri'],c['mlflow']['modele_rf'])
            client.set_model_version_tag(c['mlflow']['modele_rf'],version.version,'donnees',info['donnees_version'])
        info['version_registre']=version.version
    client.set_registered_model_alias(c['mlflow']['modele_rf'],'production','2')
    client.set_registered_model_alias(c['mlflow']['modele_rf'],'staging','1')
    prod=mlflow.sklearn.load_model('models:/remboursement-rf@production')
    probability_v2=float(prod.predict_proba(personal(v2))[0,1])
    selection=load('reports/medicament-personnel.json')
    dump('reports/C4-registre.json',{'v1':info_v1,'v2':info_v2,'production':'2','staging':'1','medicament':selection,'probabilite_v2':probability_v2})
    answer('C4',f"remboursement-rf est enregistre en v1 (donnees v1) et v2 (donnees v2). production -> 2 et staging -> 1. Charge par models:/remboursement-rf@production, le modele attribue a {selection['nom']}, CODE {selection['code']}, une probabilite de non-remboursement de {probability_v2:.6f}. Les comptes DCI proviennent ici de la v2.", ['reports/C4-registre.json'])
    client.set_registered_model_alias(c['mlflow']['modele_rf'],'production','1')
    rolled=mlflow.sklearn.load_model('models:/remboursement-rf@production')
    probability_v1=float(rolled.predict_proba(personal(v1))[0,1])
    dump('reports/C5-retour-arriere.json',{'production':client.get_model_version_by_alias(c['mlflow']['modele_rf'],'production').version,'probabilite_v1':probability_v1,'application_uri':'models:/remboursement-rf@production'})
    answer('C5',f"production pointe maintenant vers la version 1. L'URI de l'application ne change pas : models:/remboursement-rf@production. Il faut recharger le modele (ou redemarrer le processus qui l'a garde en memoire) pour appliquer le nouvel alias ; un objet deja charge n'est pas mis a jour automatiquement. Probabilite apres rechargement, variables v1 : {probability_v1:.6f}.", ['reports/C5-retour-arriere.json'])
    start_service('rf')
    valid=invoke(c['services']['rf'],personal(v1))
    invalid=invoke(c['services']['rf'],personal(v1).drop(columns='dosage'))
    dump('reports/C6-requetes-http.json',{'valide':valid,'sans_dosage':invalid})
    assert valid['code_http']==200 and invalid['code_http']==400
    answer('C6',f"Service MLflow reel sur 127.0.0.1:{c['services']['rf']}, charge depuis l'alias production (v1). Requete valide : HTTP {valid['code_http']}, {valid['reponse']}. Requete sans dosage : HTTP {invalid['code_http']}, refus de la signature pour colonne requise absente. Les corps complets des deux requetes/reponses sont joints.", ['reports/C6-requetes-http.json'])
    answer('C7',"Une application qui connait seulement les colonnes brutes ne sait pas construire ecart_br, les indicateurs et surtout nb_meme_dci. Solution : envelopper le modele dans un pretraitement versionne qui importe prepare_features, conserve les comptes DCI de l'entrainement et expose un schema brut. src/raw_service.py fournit cet adaptateur. Pour une DCI deja connue, on utilise son compte du referentiel fige ; pour une DCI inconnue, la convention explicite est 1. Un nouveau produit d'une DCI connue ne modifie pas silencieusement les comptes : leur actualisation requiert une nouvelle version du referentiel.", ['src/raw_service.py','src/prepare.py'])
    result=command([sys.executable,'-m','mlflow','run','.','--env-manager','local'], 'C8-mlflow-run.txt')
    answer('C8',"mlflow run . --env-manager local execute le point d'entree main du MLproject et le rattache a un run MLflow ; le projet declare aussi python_env.yaml et requirements.txt pour recreer un environnement en mode virtualenv. L'option local utilise l'environnement actif, donc elle n'isole pas les dependances. Un python pipeline.py direct execute le meme pipeline DVC mais ne cree pas cette enveloppe MLflow de projet. La reproduction executee ici est conservee.", ['MLproject','python_env.yaml','reports/commandes/C8-mlflow-run.txt'])

if __name__=='__main__': run()

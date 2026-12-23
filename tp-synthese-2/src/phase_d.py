"""Recherches AutoML reelles avec budgets imposes et test externe intact."""
import sys
import time
import statistics
import ctypes
import joblib
import numpy as np
import pandas as pd
import mlflow
import mlflow.sklearn
import mlflow.h2o
from mlflow.models import infer_signature
from mlflow.tracking import MlflowClient
from sklearn.metrics import f1_score, precision_score, recall_score, roc_auc_score, confusion_matrix
from .common import ROOT, FEATURES, config, seed, dump, load, setup_tracking
from .prepare import read_raw, split
from .evaluate import metrics, quality_gate
from .phase_c import personal, payload, invoke
from .services import main as start_service
from .evidence import answer

def run():
    from flaml import AutoML
    import h2o
    from h2o.automl import H2OAutoML
    c=config(); setup_tracking()
    df=read_raw(); xt,xv,yt,yv=split(df)
    runs=[]; candidates=[]
    saved=ROOT/'reports/D-flaml.json'
    if saved.exists():
        runs=load('reports/D-flaml.json')
        candidates.extend(runs)
    for budget in c['automl']['budgets_flaml']:
        if any(r.get('budget')==budget for r in runs):
            continue
        search=AutoML()
        start=time.perf_counter()
        search.fit(X_train=xt,y_train=yt,task='classification',metric='f1',time_budget=budget,
                   seed=seed(),n_jobs=c['modele']['n_jobs'], estimator_list=c['automl']['estimateurs'],
                   log_file_name=str(ROOT/f'reports/flaml-{budget}.log'),verbose=1,mlflow_logging=False)
        model=search.model.estimator
        assert np.array_equal(search.predict(xv),model.predict(xv))
        scores=metrics(model,xv,yv)
        with mlflow.start_run(run_name=f'FLAML-{budget}s') as active:
            mlflow.log_params({'outil':'FLAML','budget_secondes':budget,'graine':seed(),'algorithme':search.best_estimator,'donnees_version':'v2'})
            mlflow.log_metrics({k:v for k,v in scores.items() if isinstance(v,(int,float))})
            mlflow.log_dict(search.best_config,'automl/meilleurs-parametres.json')
            info=mlflow.sklearn.log_model(model,name='modele',signature=infer_signature(xt,model.predict(xt)),input_example=xt.head(2),serialization_format='cloudpickle')
            result={'outil':'FLAML','budget':budget,'algorithme':search.best_estimator,'configuration':search.best_config,
                    'validation_f1':float(1-search.best_loss),'duree_secondes':time.perf_counter()-start,
                    'run_id':active.info.run_id,'model_uri':info.model_uri,**scores}
        joblib.dump(model,ROOT/f'models/flaml-{budget}.joblib')
        runs.append(result); candidates.append(result)
        dump('reports/D-flaml.json',runs)
        if budget==c['automl']['budgets_flaml'][0]:
            ref=load('reports/C4-registre.json')['v2']
            answer('D1',f"FLAML, budget {budget} s, metric=f1, graine {seed()} : algorithme retenu {result['algorithme']}, F1 test {result['f1']:.6f}, contre {ref['f1']:.6f} pour la foret de reference v2. La recherche n'utilise que le train ; le F1 de validation interne est {result['validation_f1']:.6f}. La duree mesuree inclut l'entrainement final et les journaux et peut legerement depasser le budget de recherche.", ['reports/D-flaml.json',f'reports/flaml-{budget}.log'])
        else:
            earlier=runs[0]
            answer('D2',f"Budget {budget} s : {result['algorithme']}, F1 test {result['f1']:.6f}, contre {earlier['f1']:.6f} a {earlier['budget']} s ; ecart {result['f1']-earlier['f1']:+.6f}. Un budget plus long optimise davantage la validation interne mais peut favoriser ses particularites ; il ne garantit donc pas de progression sur un test externe. La recherche limitee en temps depend aussi de la charge machine, meme avec la meme graine.", ['reports/D-flaml.json'])
    (ROOT/'.local/h2o').mkdir(parents=True,exist_ok=True)
    ice_root=str(ROOT/'.local/h2o')
    if sys.platform == 'win32':
        short=ctypes.create_unicode_buffer(32768)
        ctypes.windll.kernel32.GetShortPathNameW(str(ROOT/'.local/h2o'),short,len(short))
        if short.value:
            ice_root=short.value
    h2o.init(ip='127.0.0.1',port=c['services']['h2o'],max_mem_size=c['automl']['h2o_max_mem'],nthreads=c['modele']['n_jobs'],
             ice_root=ice_root,bind_to_localhost=True)
    train=h2o.H2OFrame(xt.assign(non_rembourse=yt).reset_index(drop=True))
    train['non_rembourse']=train['non_rembourse'].asfactor()
    test=h2o.H2OFrame(xv.reset_index(drop=True))
    automl=H2OAutoML(max_models=c['automl']['h2o_max_models'],seed=seed(),exclude_algos=c['automl']['h2o_exclude_algos'],
            sort_metric=c['automl']['h2o_sort_metric'],nfolds=c['automl']['h2o_nfolds'],project_name=f"remboursement-{c['identite']['matricule']}")
    automl.train(x=FEATURES,y='non_rembourse',training_frame=train)
    board=automl.leaderboard.as_data_frame()
    board.to_csv(ROOT/'reports/D3-h2o-classement.csv',index=False)
    probabilities=automl.leader.predict(test).as_data_frame()['p1'].to_numpy()
    labels=(probabilities>=c['qualite']['seuil_prediction']).astype(int)
    scores={'f1':float(f1_score(yv,labels)),'precision':float(precision_score(yv,labels,zero_division=0)),
            'rappel':float(recall_score(yv,labels,zero_division=0)),'auc':float(roc_auc_score(yv,probabilities)),
            'matrice_confusion':confusion_matrix(yv,labels,labels=[0,1]).tolist()}
    with mlflow.start_run(run_name='H2O-10-modeles') as active:
        mlflow.log_params({'outil':'H2O','graine':seed(),'max_models':c['automl']['h2o_max_models'],'exclude_algos':'DeepLearning',
                          'sort_metric':c['automl']['h2o_sort_metric'],'donnees_version':'v2','modele_leader':automl.leader.model_id})
        mlflow.log_metrics({k:v for k,v in scores.items() if isinstance(v,(int,float))})
        model_info=mlflow.h2o.log_model(automl.leader,name='modele',signature=infer_signature(xt,automl.leader.predict(h2o.H2OFrame(xt.head(2))).as_data_frame()),input_example=xt.head(2))
        result={'outil':'H2O','algorithme':automl.leader.algo,'modele_leader':automl.leader.model_id,
                'metrique_classement':c['automl']['h2o_sort_metric'],'run_id':active.info.run_id,'model_uri':model_info.model_uri,**scores}
    dump('reports/D3-h2o.json',result); candidates.append(result)
    answer('D3',f"H2O AutoML : max_models={c['automl']['h2o_max_models']}, graine {seed()}, DeepLearning exclu. Leader : {result['modele_leader']} ({result['algorithme']}). Le classement utilise {c['automl']['h2o_sort_metric']} en validation croisee, pas le test. F1 sur notre test v2 au seuil 0,5 : {scores['f1']:.6f}. max_models ne compte pas les ensembles empiles ; le classement peut donc comporter plus de dix lignes tout en respectant la limite H2O de dix modeles de base.", ['reports/D3-h2o.json','reports/D3-h2o-classement.csv'])
    best=max(candidates,key=lambda r:r['f1'])
    quality_gate(best)
    version=mlflow.register_model(best['model_uri'],c['mlflow']['modele_automl'])
    MlflowClient().set_registered_model_alias(c['mlflow']['modele_automl'],'production',version.version)
    start_service('automl')
    frame=personal(df)
    timings={}
    for key in ['rf','automl']:
        url=f"http://127.0.0.1:{c['services'][key]}/invocations"
        import requests
        with requests.Session() as session:
            for _ in range(c['services']['chauffe_latence']):
                response=session.post(url,json=payload(frame),timeout=90); response.raise_for_status()
            measured=[]
            for _ in range(c['services']['requetes_latence']):
                start=time.perf_counter(); response=session.post(url,json=payload(frame),timeout=90); response.raise_for_status()
                measured.append((time.perf_counter()-start)*1000)
        timings[key]={'n':len(measured),'mediane_ms':statistics.median(measured),'mesures_ms':measured,'reponse':response.json()}
    dump('reports/D4-latences.json',{'meilleur':best,'version':version.version,'services':timings})
    answer('D4',f"Le meilleur AutoML mesure en F1 test est {best['outil']} / {best['algorithme']}, F1={best['f1']:.6f}. Il est enregistre sous remboursement-automl, alias production, et servi sur 8100. Apres {c['services']['chauffe_latence']} requetes de chauffe, medianes de {c['services']['requetes_latence']} appels HTTP locaux sequentiels : RF {timings['rf']['mediane_ms']:.3f} ms ; AutoML {timings['automl']['mediane_ms']:.3f} ms. Cette mesure inclut le serveur et la serialisation, sans charge concurrente. Le RF servi reste v1 apres C5 ; l'AutoML utilise v2 : la latence se compare, les scores ne sont pas un comparatif sur la meme version. Le choix du meilleur sur le test est demande ici ; il faut une validation independante avant production reelle.", ['reports/D4-latences.json'])
    print('AutoML termine',flush=True)

if __name__=='__main__': run()

"""Explications et audit, exclusivement sur la reference v1 pour F1-F12."""
import math
import sys
import joblib
import numpy as np
import pandas as pd
import matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from sklearn.inspection import permutation_importance, PartialDependenceDisplay, partial_dependence
from sklearn.tree import DecisionTreeClassifier, export_text
from fairlearn.metrics import MetricFrame, selection_rate, false_positive_rate
from sklearn.metrics import f1_score
from .common import ROOT, FEATURES, config, seed, dump, load, setup_tracking
from .prepare import read_raw, split, prepare_features, target
from .train import estimator
from .evaluate import metrics
from .phase_c import personal
from .evidence import answer

def figure(name):
    plt.tight_layout()
    plt.savefig(ROOT/'reports/figures'/name,dpi=160,bbox_inches='tight')
    plt.close()
    return 'reports/figures/'+name

def fairness(model,x,y,groups):
    frame=MetricFrame(metrics={'taux_prediction_1':selection_rate,'taux_fausses_alertes':false_positive_rate},
                      y_true=y,y_pred=model.predict(x),sensitive_features=groups)
    result=frame.by_group.reset_index().to_dict(orient='records')
    return {'par_groupe':result,'ecarts_max_min':frame.difference().to_dict()}

def run():
    import shap
    from lime.lime_tabular import LimeTabularExplainer
    c=config(); df=read_raw(ROOT/'.local/source-v1.xlsx')
    xt,xv,yt,yv=split(df)
    model=joblib.load(ROOT/'models/reference-v1.joblib')
    person=personal(df); selection=load('reports/medicament-personnel.json')
    base_metrics=metrics(model,xv,yv)
    (ROOT/'reports/figures').mkdir(parents=True,exist_ok=True)
    perm=permutation_importance(model,xv,yv,n_repeats=c['explications']['repetitions_permutation'],scoring='f1',random_state=seed(),n_jobs=c['modele']['n_jobs'])
    xv_plot=xv.astype(float)
    importance=pd.DataFrame({'variable':FEATURES,'permutation_moyenne':perm.importances_mean,'permutation_ecart_type':perm.importances_std,'mdi':model.feature_importances_})
    importance.to_csv(ROOT/'reports/F1-importances.csv',index=False)
    fig,axes=plt.subplots(1,2,figsize=(11,4))
    for ax,col,title in [(axes[0],'permutation_moyenne','Permutation - diminution du F1 test'),(axes[1],'mdi','MDI - diminution impurete train')]:
        data=importance.sort_values(col)
        ax.barh(data['variable'],data[col],color='#198a88'); ax.set_title(title); ax.grid(axis='x',alpha=.2)
    chart=figure('F1-importances.png')
    top_perm=importance.nlargest(3,'permutation_moyenne')[['variable','permutation_moyenne']].to_dict('records')
    top_mdi=importance.nlargest(3,'mdi')[['variable','mdi']].to_dict('records')
    answer('F1',f"Permutation (10 repetitions, scoring F1, test v1, G={seed()}) : {top_perm}. MDI de la foret : {top_mdi}. La MDI mesure la baisse d'impurete pendant l'apprentissage et favorise les variables offrant de nombreux seuils. La permutation mesure la perte de F1 sur le test ; les variables correlees peuvent se partager ou masquer leur importance. Les deux valeurs n'ont pas la meme unite.", ['reports/F1-importances.csv'],[chart])
    fig,axes=plt.subplots(1,2,figsize=(11,4))
    PartialDependenceDisplay.from_estimator(model,xv_plot,['nb_meme_dci','ppv'],kind='both',subsample=c['explications']['echantillon_ice'],
                random_state=seed(),grid_resolution=c['explications']['grille_pdp'],ax=axes,ice_lines_kw={'alpha':.12,'color':'#73839f'},pd_line_kw={'color':'#b45343','linewidth':3})
    chart=figure('F2-pdp-ice.png')
    summaries={}
    for name in ['nb_meme_dci','ppv']:
        dependence=partial_dependence(model,xv_plot,[name],kind='both',grid_resolution=c['explications']['grille_pdp'])
        avg=dependence['average'][0]; ice=dependence['individual'][0]
        summaries[name]={'grille':dependence['grid_values'][0].tolist(),'pdp':avg.tolist(),
                         'variation_ice_ecart_type':float(np.std(ice[:,-1]-ice[:,0]))}
    dump('reports/F2-pdp.json',summaries)
    answer('F2',"Les deux PDP et leurs courbes ICE sont joints avec leurs grilles numeriques. Les effets sont des paliers non lineaires, comme attendu pour une foret. Les ICE n'ont pas toutes la meme pente ni la meme amplitude : l'effet d'un prix ou d'une frequence DCI depend des autres caracteristiques, ce qui indique des interactions. Ces courbes ne sont pas causales ; modifier ppv seul laisse ecart_br inchange et peut creer des combinaisons incoherentes. Une PDP doit donc etre interpretee comme un diagnostic du modele.", ['reports/F2-pdp.json'],[chart])
    probability=float(model.predict_proba(person)[0,1]); predicted=int(probability>=c['qualite']['seuil_prediction'])
    detail={**selection,'probabilite':probability,'prediction':predicted,'classe_reelle':1,'modele':'RF reference v1','metriques_test':base_metrics}
    dump('reports/F3-personnel.json',detail)
    answer('F3',f"{selection['nom']}, DCI {selection['dci']}, CODE {selection['code']}. Variables : {selection['variables']}. Probabilite de non-remboursement {probability:.6f}. Au seuil {c['qualite']['seuil_prediction']}, prediction {predicted}, classe reelle 1 : "+('classement correct.' if predicted==1 else 'faux negatif, donc classement incorrect.'), ['reports/F3-personnel.json'])
    background=xt.sample(n=min(c['explications']['fond_shap'],len(xt)),random_state=seed())
    explainer=shap.TreeExplainer(model,data=background,model_output='probability',feature_perturbation='interventional')
    explanation=explainer(person)
    values=explanation.values[0,:,1] if explanation.values.ndim==3 else explanation.values[0]
    base=float(explanation.base_values[0,1] if explanation.base_values.ndim==2 else explanation.base_values[0])
    contributions=[{'variable':name,'valeur':float(person.iloc[0][name]),'contribution':float(value)} for name,value in zip(FEATURES,values)]
    top=sorted(contributions,key=lambda r:abs(r['contribution']),reverse=True)[:3]
    reconstructed=base+float(values.sum())
    assert abs(reconstructed-probability)<c['explications']['tolerance_additivite']
    dump('reports/F4-shap.json',{'base':base,'contributions':contributions,'trois_principales':top,'somme_contributions':float(values.sum()),'base_plus_somme':reconstructed,'prediction':probability,'erreur_additivite':abs(reconstructed-probability)})
    data=pd.DataFrame(contributions).sort_values('contribution')
    plt.figure(figsize=(8,4)); plt.barh(data['variable'],data['contribution'],color=['#bf594c' if v>0 else '#278b9b' for v in data['contribution']]); plt.axvline(0,color='#333',lw=.8); plt.title(f"SHAP - {selection['nom']} - classe non remboursee"); plt.xlabel('Contribution a la probabilite')
    chart=figure('F4-shap-personnel.png')
    answer('F4',f"TreeSHAP interventional, fond de {len(background)} lignes du train, sortie probabilite classe 1 : base={base:.9f}. Trois contributions absolues principales : {top}. Verification : {base:.9f} + ({values.sum():+.9f}) = {reconstructed:.9f}, prediction={probability:.9f}, erreur={abs(reconstructed-probability):.2e}. Un signe positif augmente le score de non-remboursement ; un signe negatif le diminue. Le choix du fond influence les valeurs.", ['reports/F4-shap.json'],[chart])
    names={'prix_br':'la base de remboursement','ecart_br':"l'ecart entre prix public et base",'ppv':'le prix public','ph':"le prix a l'hopital",'dosage':'le dosage','generique':'le statut generique','nb_meme_dci':'le nombre de presentations de la molecule','injectable':'la forme injectable','comprime':'la forme comprime'}
    reasons=', '.join(names[r['variable']] for r in top[:2])
    text=f"Pour {selection['nom']}, le modele estime le risque de non-remboursement a {100*probability:.1f} %, ce qui "+('le place dans les dossiers a examiner en priorite.' if predicted else 'ne le place pas dans les dossiers prioritaires, alors que ce produit est effectivement non rembourse.')+f" Cette estimation s'appuie surtout sur {reasons} ; elle decrit les donnees historiques et doit etre verifiee par un gestionnaire."
    answer('F5',text,['reports/F3-personnel.json','reports/F4-shap.json'])
    changed=person.copy(); changed['generique']=1-changed['generique']
    flipped=float(model.predict_proba(changed)[0,1])
    candidates=df.loc[df['DCI1'].eq(selection['dci']) & df['CODE'].astype(str).ne(selection['code'])]
    plausible=None
    if len(candidates):
        allx=prepare_features(df); features=allx.loc[candidates.index]
        scale=xt.std().replace(0,1)
        distances=((features-person.iloc[0])/scale).pow(2).sum(axis=1)
        nearest=distances.idxmin(); row=df.loc[nearest]
        plausible={'nom':str(row['NOM']),'code':str(row['CODE']),'dci':str(row['DCI1']),'variables':allx.loc[nearest].to_dict(),'probabilite':float(model.predict_proba(allx.loc[[nearest]])[0,1]),'classe_reelle':int(target(df).loc[nearest])}
    dump('reports/F6-contrefactuels.json',{'original':probability,'statut_inverse':flipped,'autre_produit_existant':plausible})
    answer('F6',f"En inversant uniquement generique, probabilite={flipped:.6f} contre {probability:.6f}. Le statut d'un produit commercialise n'est pas librement modifiable : ce test de sensibilite n'est pas une intervention realisable sur le meme produit. Un scenario plausible est de comparer un autre produit reel de meme DCI : {plausible}. Cela change plusieurs attributs de facon coherente. Il ne s'agit d'un contrefactuel qui inverse la classe que si sa probabilite franchit effectivement 0,5 ; aucune inversion n'est garantie.", ['reports/F6-contrefactuels.json'])
    lime_results=[]
    for offset in c['explications']['graines_lime']:
        random_seed=seed()+offset
        lime=LimeTabularExplainer(xt.to_numpy(),feature_names=FEATURES,class_names=['rembourse','non rembourse'],mode='classification',
                    categorical_features=[FEATURES.index(n) for n in ['generique','injectable','comprime']],random_state=random_seed,discretize_continuous=True)
        local=lime.explain_instance(person.iloc[0].to_numpy(),lambda a:model.predict_proba(pd.DataFrame(a,columns=FEATURES)),labels=(1,),
                    num_features=len(FEATURES),num_samples=c['explications']['echantillons_lime'])
        weights=dict(local.local_exp[1])
        lime_results.append({'graine':random_seed,'r2_local':float(local.score),**{n:float(weights.get(i,0)) for i,n in enumerate(FEATURES)}})
    lime_frame=pd.DataFrame(lime_results); lime_frame.to_csv(ROOT/'reports/F7-lime.csv',index=False)
    stable=[n for n in FEATURES if len(set(np.sign(lime_frame[n])))==1]
    changing=[n for n in FEATURES if len(set(np.sign(lime_frame[n])))>1]
    answer('F7',f"LIME a ete execute avec les graines {[r['graine'] for r in lime_results]}, {c['explications']['echantillons_lime']} perturbations chacune. Signes stables : {stable}. Signes variables : {changing}. Les poids et fidelites locales R2 sont joints. Pour l'explication finale, je retiens prioritairement les effets forts concordants avec SHAP et stables, et j'ecarte les petits effets dont le signe varie. Les perturbations independantes de LIME peuvent aussi violer la relation ppv-prix_br=ecart_br.", ['reports/F7-lime.csv'])
    before=fairness(model,xv,yv,xv['generique'])
    without=estimator().fit(xt.drop(columns='generique'),yt)
    after=fairness(without,xv.drop(columns='generique'),yv,xv['generique'])
    dump('reports/F8-equite.json',{'avec_generique':before,'sans_generique':after,'f1_sans_generique':metrics(without,xv.drop(columns='generique'),yv)['f1']})
    answer('F8',f"Fairlearn, groupe 0=princeps, 1=generique, test v1 : avec generique {before} ; sans generique {after}. Le taux de fausses alertes est FP/(FP+TN) parmi les produits reellement rembourses, et non parmi tous les produits. Retirer une variable ne supprime pas ses proxys (prix, formes, frequence DCI). Les groupes ne sont donc pas rendus equitables par cette seule suppression. Un groupe avec davantage de fausses alertes subit plus de dossiers prioritaires injustifies : charge des gestionnaires et controles supplementaires pour les laboratoires/produits concernes. Ces groupes de produits ne sont pas des categories de personnes proteges et ces mesures ne prouvent pas une discrimination clinique.", ['reports/F8-equite.json'])
    retained=[n for n in FEATURES if n not in ['prix_br','ecart_br']]
    no_leak=estimator().fit(xt[retained],yt)
    no_leak_metrics=metrics(no_leak,xv[retained],yv)
    dump('reports/F9-fuite-prix.json',{'avec_prix_br':base_metrics,'sans_prix_br_et_ecart_br':no_leak_metrics,'variables_sans_fuite_prix':retained})
    answer('F9',f"PRIX_BR est fixe lors de la procedure de remboursement : il n'est pas disponible avant cette decision pour un produit nouveau. L'utiliser dans ce scenario constitue une fuite temporelle ; ecart_br en est aussi derive. F1 reference={base_metrics['f1']:.6f}, sans prix_br et ecart_br={no_leak_metrics['f1']:.6f}, ecart={no_leak_metrics['f1']-base_metrics['f1']:+.6f}. Meme si la performance reste elevee, cela ne rend pas PRIX_BR admissible a l'avance. Le modele impose reste un exercice historique, a ne pas utiliser pour decider le remboursement d'un nouveau medicament ; il faut redefinir les variables disponibles au moment de la prediction et une validation temporelle.", ['reports/F9-fuite-prix.json'])
    logistic=estimator('logistic').fit(xt,yt)
    log_scores=metrics(logistic,xv,yv)
    scaler=logistic.named_steps['standardscaler']; reg=logistic.named_steps['logisticregression']
    index=FEATURES.index('generique'); beta=float(reg.coef_[0,index]); odds_std=math.exp(beta); odds_binary=math.exp(beta/scaler.scale_[index])
    tree=DecisionTreeClassifier(max_depth=2,random_state=seed()).fit(xt,yt)
    rules=export_text(tree,feature_names=FEATURES)
    (ROOT/'reports/F10-regles-arbre.txt').write_text(rules,encoding='utf-8')
    dump('reports/F10-modeles-lisibles.json',{'rf':base_metrics,'logistique':log_scores,'coefficient_generique_standardise':beta,'rapport_cotes_1_ecart_type':odds_std,'rapport_cotes_passage_0_a_1':odds_binary,'arbre_profondeur2':metrics(tree,xv,yv)})
    answer('F10',f"Regression logistique standardisee : F1={log_scores['f1']:.6f}, foret={base_metrics['f1']:.6f}. Coefficient generique={beta:+.6f}, rapport de cotes pour +1 ecart-type={odds_std:.6f}. Pour le passage reel princeps(0)->generique(1), le rapport conditionnel vaut exp(beta/ecart-type)={odds_binary:.6f} ; ce n'est pas une causalite. Les regles d'un arbre de profondeur 2 sont jointes. L'ecart avec la foret montre la valeur des interactions et des effets non lineaires que le score logistique additif et l'arbre court ne representent pas tous.", ['reports/F10-modeles-lisibles.json','reports/F10-regles-arbre.txt'])
    card=f'''# Fiche modele - remboursement-rf\n\n## Identite\nAuteur : {c['identite']['nom']} ; matricule {c['identite']['matricule']} ; G={seed()}.\nForet aleatoire : {c['modele']['n_estimators']} arbres, profondeur {c['modele']['max_depth']}.\n\n## Usage prevu\nExercice de reproduction historique et aide exploratoire au tri de dossiers, avec validation humaine.\nAucune decision clinique, administrative ou automatique de remboursement.\n\n## Donnees et cible\nReferentiel CNOPS 2014, portail data.gov.ma, ODbL ; 5917 presentations.\nClasse 1 : TAUX_REMBOURSEMENT=0%. Les neuf variables et leur ordre sont dans src/common.py.\nDecoupage 75/25 stratifie avec G={seed()}. Reference et explications : v1.\n\n## Performance\nF1={base_metrics['f1']:.6f}, precision={base_metrics['precision']:.6f}, rappel={base_metrics['rappel']:.6f}, AUC={base_metrics['auc']:.6f} sur le test v1.\nRegle d'entree au registre : F1 >= {c['qualite']['seuil_f1']}.\n\n## Explicabilite\nPermutation, MDI, PDP/ICE, SHAP et stabilite LIME : reports/F1 a F7 et reports/figures.\nL'explication est associative ; les scenarios perturbes ne sont pas necessairement plausibles.\n\n## Limites, fuite de donnees et equite\nPRIX_BR et ecart_br sont indisponibles avant la decision de remboursement et creent une fuite dans ce scenario.\nF1 sans ces variables : {no_leak_metrics['f1']:.6f}. Ce resultat ne suffit pas a valider un usage prospectif.\nLes frequences DCI utilisent le referentiel complet selon le sujet ; un nouveau contexte exige un comptage fige et versionne.\nLes dosages complexes et manquants sont remplaces par 0, avec perte d'information et unites heterogenes.\nLes ecarts princeps/generiques ne disparaissent pas necessairement apres suppression de generique : reports/F8-equite.json.\nLe test a servi aux comparaisons imposees ; prevoir validation externe, temporelle, et revue metier avant tout usage reel.\nLes donnees datent de 2014 et ne representent pas l'etat courant du remboursement.\n\n## Deploiement et suivi\nRegistre MLflow : remboursement-rf ; alias production restaure sur v1 en C5.\nRecharger le modele lors d'un changement d'alias. Services uniquement en localhost.\nFlux Prefect : reentrainement-medicaments, controles qualite puis explicabilite avant enregistrement staging.\n\n## Reproductibilite\nparams.yaml, requirements.txt fige, dvc.yaml/dvc.lock, tags donnees-v1 et donnees-v2.\nLes recherches AutoML limitees en temps ne sont pas garanties identiques bit a bit.\n'''
    (ROOT/'MODEL_CARD.md').write_text(card,encoding='utf-8')
    mlflow=setup_tracking(); prod=load('reports/C4-registre.json')['v1']
    with mlflow.start_run(run_id=prod['run_id']):
        mlflow.log_artifacts(str(ROOT/'reports/figures'),'explications')
        mlflow.log_artifact(str(ROOT/'MODEL_CARD.md'),'documentation')
        for path in (ROOT/'reports').glob('F*.json'): mlflow.log_artifact(str(path),'audit')
    answer('F12',f"Les graphiques d'explication et MODEL_CARD.md sont journalises dans le run de production v1 {prod['run_id']}. La rubrique la plus delicate est l'usage prevu et les limites : il faut concilier un score historique eleve avec la fuite temporelle de PRIX_BR et l'absence de validation prospective. Une bonne metrique ne suffit donc pas a autoriser une decision reelle.", ['MODEL_CARD.md','reports/C4-registre.json'])
    # F11 est execute avec la vraie bibliotheque et l'add-on Orange, dans son environnement dedie.
    print('Explications F1-F10/F12 terminees',flush=True)

if __name__=='__main__': run()

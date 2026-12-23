"""Execute les manipulations A/B et conserve leurs sorties reelles."""
import shutil
import sys
import pandas as pd
import yaml
from .common import ROOT, FEATURES, config, seed, dump, md5, load
from .prepare import read_raw, target, prepare_features, split, validate_raw
from .evidence import answer, command, commit, git

PY = sys.executable

def save_params(c):
    (ROOT / 'params.yaml').write_text(yaml.safe_dump(c, allow_unicode=True, sort_keys=False), encoding='utf-8')

def phase_a():
    c = config()
    df = read_raw()
    command(['git','check-ignore','-v','.venv/','mlruns/'], 'A1-git-ignore.txt')
    answer('A1', 'git check-ignore -v .venv/ mlruns/ affiche les deux regles de .gitignore et les chemins ignores. Un git add ordinaire ne les ajoute pas ; git add -f pourrait toutefois forcer cet ajout.', ['reports/commandes/A1-git-ignore.txt'])
    source = load('reports/source-integrite.json')
    answer('A2', f"Fichier original : {source['taille_octets']} octets ; MD5 {source['md5']}. Licence : {source['licence']}. Derniere modification de la fiche : {source['fiche_modifiee']} UTC ; celle de la ressource : {source['ressource_modifiee']} UTC. Ces dates ne sont pas la date de telechargement.", ['reports/source-integrite.json','reports/source-portail.json'])
    y = target(df)
    info = {'lignes':len(df), 'colonnes':len(df.columns), 'non_rembourses':int(y.sum()), 'pourcentage_non_rembourses':round(100*y.mean(),2)}
    dump('reports/A3-effectifs.json', info)
    answer('A3', f"{len(df)} lignes, {len(df.columns)} colonnes ; {int(y.sum())} presentations non remboursees, soit {100*y.mean():.2f} %.", ['reports/A3-effectifs.json'])
    dos = df['DOSAGE1']
    bad = pd.to_numeric(dos, errors='coerce').isna()
    examples = dos[bad & dos.notna()].astype(str).value_counts().head(10).to_dict()
    dump('reports/A4-dosages.json', {'vides':int(dos.isna().sum()),'non_convertibles_vides_inclus':int(bad.sum()),'exemples':examples})
    answer('A4', f"DOSAGE1 contient {int(dos.isna().sum())} cellules vides et {int(bad.sum())} valeurs non convertibles, vides compris. Exemples observes : {list(examples)[:3]}. Les dosages composes, intervalles et formulations textuelles ne sont pas un nombre unique ; leur signification doit aussi tenir compte de UNITE_DOSAGE1. Les remplacer par 0 confond absence, formulation complexe et dosage nul et perd l'information des constituants.", ['reports/A4-dosages.json'])
    counts = df['DCI1'].value_counts(dropna=False)
    dump('reports/A5-dci.json', counts.head(15).to_dict())
    answer('A5', f"La DCI la plus representee est {counts.index[0]}, avec {int(counts.iloc[0])} presentations. nb_meme_dci peut capter la diffusion de la molecule et l'etendue de son offre commerciale ; c'est une association, pas une cause du remboursement. Son comptage sur le referentiel complet est impose ici et suppose ce referentiel disponible a l'inference.", ['reports/A5-dci.json'])
    xt,xv,yt,yv = split(df)
    dump('reports/A6-decoupage.json', {'graine':seed(),'train':len(xt),'test':len(xv),'positifs_test':int(yv.sum()),'taux_test':float(yv.mean()),'taux_global':float(y.mean())})
    pos = df.loc[y.eq(1)].iloc[seed() % c['donnees']['effectif_personnel']]
    xpersonal = prepare_features(df).loc[[pos.name]]
    dump('reports/medicament-personnel.json', {'rang':seed() % c['donnees']['effectif_personnel'], 'ligne_source':int(pos.name),
        'nom':str(pos['NOM']), 'dci':str(pos['DCI1']), 'code':str(pos['CODE']), 'variables':xpersonal.iloc[0].to_dict(), 'cible':1})
    xpersonal.to_csv(ROOT / 'reports/medicament-personnel.csv', index=False)
    answer('A6', f"G={seed()} ; {len(xt)} lignes d'entrainement et {len(xv)} de test. Le test contient {int(yv.sum())} classe 1, soit {100*yv.mean():.4f} %, contre {100*y.mean():.4f} % globalement. La stratification conserve les proportions a l'arrondi des effectifs pres. Medicament personnel : rang {seed() % c['donnees']['effectif_personnel']} parmi les 1977 non rembourses (rang initial 0), {pos['NOM']}.", ['reports/A6-decoupage.json','reports/medicament-personnel.json'])

def phase_b_donnees():
    c = config()
    rawpath = ROOT / c['donnees']['fichier']
    if not (ROOT / '.dvc/config').exists():
        command([PY,'-m','dvc','init'], 'B1-dvc-init.txt')
    command([PY,'-m','dvc','add',c['donnees']['fichier']], 'B1-dvc-add.txt')
    pointer = rawpath.with_suffix('.xlsx.dvc').relative_to(ROOT).as_posix()
    answer('B1', f"Git suit {pointer}, data/brut/.gitignore et les metadonnees .dvc/ (hors cache). Le pointeur contient l'empreinte MD5 {md5(rawpath)}, identique a A2 : elle porte sur les octets du fichier original, pas sur les valeurs calculees.", [pointer,'reports/commandes/B1-dvc-add.txt'])
    command([PY,'-m','dvc','remote','add','--force','-d','local','../stockage-dvc'], 'B2-remote.txt')
    # Verification avant toute copie : le nom DVC "remote" designe ici un
    # repertoire du disque local, dans le workspace, sans serveur distant.
    local_url = command([PY,'-c',"from dvc.repo import Repo; print(Repo().config['remote']['local']['url'])"], 'B2-destination-verifiee.txt').stdout.strip()
    assert (ROOT / local_url).resolve() == (ROOT.parent / 'stockage-dvc').resolve()
    command([PY,'-m','dvc','push','-r','local'], 'B2-push.txt')
    storage = ROOT.parent / 'stockage-dvc'
    objects = [str(p.relative_to(storage)) for p in storage.rglob('*') if p.is_file()]
    dump('reports/B2-stockage.json', objects)
    answer('B2', f"Le depot configure le remote local ../stockage-dvc. Apres dvc push, les objets sont stockes sous files/md5/ : {objects}. Les noms representent les empreintes de contenu ; les deux premiers caracteres servent de sous-repertoire. Ce ne sont pas des donnees chiffrees.", ['.dvc/config','reports/B2-stockage.json','reports/commandes/B2-push.txt'])
    git('tag','donnees-v1')
    original = read_raw()
    v2 = original.loc[original['PPV'].ne(0)].copy()
    v2.to_excel(rawpath,index=False,engine='openpyxl')
    command([PY,'-m','dvc','add',c['donnees']['fichier']], 'B3-add-v2.txt')
    command([PY,'-m','dvc','push','-r','local'], 'B3-push-v2.txt')
    commit('B3','Creer la v2 sans PPV nul et son pointeur DVC')
    git('tag','donnees-v2')
    command(['git','checkout','donnees-v1','--',pointer], 'B3-retour-git-v1.txt')
    command([PY,'-m','dvc','checkout',c['donnees']['fichier']+'.dvc'], 'B3-retour-dvc-v1.txt')
    restored = {'taille':rawpath.stat().st_size,'md5':md5(rawpath),'lignes':len(read_raw())}
    dump('reports/B3-restauration-v1.json', restored)
    assert restored['md5'] == c['donnees']['md5_v1']
    command(['git','checkout','donnees-v2','--',pointer], 'B3-retour-git-v2.txt')
    command([PY,'-m','dvc','checkout',c['donnees']['fichier']+'.dvc'], 'B3-retour-dvc-v2.txt')
    answer('B3', f"La v2 comporte {len(v2)} lignes, apres retrait de {len(original)-len(v2)} PPV nuls. Restauration exacte : git checkout donnees-v1 -- {pointer}, puis dvc checkout {pointer}. Preuve mesuree : {restored}. La v2 est ensuite restauree pour la suite. L'original telecharge est conserve dans le cache DVC ; il n'est jamais ecrase sans versionnement.", ['reports/B3-restauration-v1.json','reports/commandes/B3-retour-dvc-v1.txt',pointer])

def phase_b():
    c=config()
    if not (ROOT/'reports/reponses/B3.json').exists():
        phase_b_donnees()
    command([PY,'-m','dvc','repro'], 'B4-premier-repro.txt')
    command([PY,'-m','dvc','dag'], 'dvc-dag.txt')
    command([PY,'-m','dvc','dag','--dot'], 'dvc-dag.dot')
    answer('B4', "Graphe : XLSX -> preparer -> entrainer -> evaluer ; le test prepare alimente aussi evaluer. preparer depend du XLSX, de prepare.py et common.py ; parametres identite/preparation/donnees ; sorties train/test, comptes DCI et bilan de preparation. entrainer depend du train et du code ; parametres modele/identite/MLflow/seuil ; sorties candidat.joblib et identifiant du run. evaluer depend du candidat, du run et du test ; parametre seuil F1 ; sortie metriques.json. Le detail exact est dans dvc.yaml.", ['dvc.yaml','dvc.lock','reports/commandes/dvc-dag.txt'])
    command([PY,'-m','dvc','repro'], 'B5-second-repro.txt')
    c['modele']['max_depth']=8
    save_params(c)
    command([PY,'-m','dvc','repro'], 'B5-profondeur-modifiee.txt')
    c['modele']['max_depth']=12
    save_params(c)
    answer('B5', "La seconde execution annonce que les etapes sont inchangees et le pipeline a jour. Modifier seulement modele.max_depth relance entrainer puis evaluer ; preparer ne depend pas de modele.max_depth et ses donnees/parametres restent identiques. Les sorties de commandes montrent ce comportement.", ['reports/commandes/B5-second-repro.txt','reports/commandes/B5-profondeur-modifiee.txt'])
    results=[]
    for depth in [8,12,16]:
        command([PY,'-m','dvc','exp','run','--name',f'profondeur-{depth}','--set-param',f'modele.max_depth={depth}'], f'B6-profondeur-{depth}.txt')
        results.append({'profondeur':depth, **load('reports/pipeline/metriques.json')})
    pd.DataFrame([{k:v for k,v in r.items() if k!='matrice_confusion'} for r in results]).to_csv(ROOT/'reports/B6-comparaison.csv',index=False)
    command([PY,'-m','dvc','exp','show','--no-pager','--precision','6'], 'dvc-exp-show.txt')
    best=max(results,key=lambda r:(r['f1'],-r['profondeur']))
    answer('B6', 'Les experiences ont ete lancees avec dvc exp run --set-param modele.max_depth=8, 12 et 16, sans edition manuelle pour cette comparaison. Resultats : '+str([{ 'profondeur':r['profondeur'],'f1':r['f1']} for r in results])+f". La profondeur {best['profondeur']} maximise le F1 observe (en cas d'egalite, preference a la plus petite). Cette comparaison demandee utilise le test ; pour un choix de production rigoureux il faudrait un jeu de validation distinct. Le modele de reference impose reste la profondeur 12.", ['reports/B6-comparaison.csv','reports/commandes/dvc-exp-show.txt'])
    original=read_raw(ROOT/'.local/source-v1.xlsx')
    invalid = original.drop(columns='PPV')
    try: validate_raw(invalid)
    except ValueError as exc: failure=str(exc)
    else: raise AssertionError('La validation a accepte un fichier sans PPV')
    dump('reports/B7-validation.json', {'regles':validate_raw(original)['regles'],'message_absence_ppv':failure})
    answer('B7', 'La preparation refuse les schemas incomplets, les taux hors {0%,70%}, et les prix manquants/non numeriques/non finis/negatifs. Essai reel sur une copie sans PPV : '+failure+'. Le fichier brut utilise par le pipeline reste intact.', ['src/prepare.py','reports/B7-validation.json','tests/test_preparation.py'])
    c=config(); c['modele']['max_depth']=2; save_params(c)
    result=command([PY,'-m','dvc','repro'], 'B8-profondeur-2.txt',check=False)
    scores=load('reports/pipeline/metriques.json')
    dump('reports/B8-profondeur2.json', {'code_sortie':result.returncode,**scores,'seuil':c['qualite']['seuil_f1']})
    if scores['f1'] < c['qualite']['seuil_f1']:
        assert result.returncode != 0
        response='evaluer echoue sur la barriere qualite ; aucun modele ne doit entrer au registre'
    else:
        response="le modele franchit le seuil sur ces donnees ; il ne faut pas inventer un echec : la regle porte sur le F1 mesure, pas sur la profondeur"
    answer('B8', f"Profondeur 2 : F1={scores['f1']:.6f}, seuil={c['qualite']['seuil_f1']:.2f} ; {response}. Le F1 est lu dans reports/pipeline/metriques.json apres calcul sur le test ; le seuil vient de params.yaml. Code de sortie DVC : {result.returncode}.", ['reports/B8-profondeur2.json','reports/commandes/B8-profondeur-2.txt'])
    c['modele']['max_depth']=12; save_params(c)
    command([PY,'-m','dvc','repro'], 'B8-retour-reference.txt')
    command([PY,'-m','dvc','push','-r','local'], 'B8-push-pipeline.txt')
    commit('B8','Restaurer la reference imposee et sauvegarder le pipeline')

if __name__ == '__main__':
    import argparse
    p=argparse.ArgumentParser(); p.add_argument('phase',choices=['A','B'])
    {'A':phase_a,'B':phase_b}[p.parse_args().phase]()

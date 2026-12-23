# Fiche modele - remboursement-rf

## Identite
Auteur : Laribi Taha ; matricule R-2023-000048 ; G=48.
Foret aleatoire : 200 arbres, profondeur 12.

## Usage prevu
Exercice de reproduction historique et aide exploratoire au tri de dossiers, avec validation humaine.
Aucune decision clinique, administrative ou automatique de remboursement.

## Donnees et cible
Referentiel CNOPS 2014, portail data.gov.ma, ODbL ; 5917 presentations.
Classe 1 : TAUX_REMBOURSEMENT=0%. Les neuf variables et leur ordre sont dans src/common.py.
Decoupage 75/25 stratifie avec G=48. Reference et explications : v1.

## Performance
F1=0.757322, precision=0.785249, rappel=0.731313, AUC=0.910125 sur le test v1.
Regle d'entree au registre : F1 >= 0.65.

## Explicabilite
Permutation, MDI, PDP/ICE, SHAP et stabilite LIME : reports/F1 a F7 et reports/figures.
L'explication est associative ; les scenarios perturbes ne sont pas necessairement plausibles.

## Limites, fuite de donnees et equite
PRIX_BR et ecart_br sont indisponibles avant la decision de remboursement et creent une fuite dans ce scenario.
F1 sans ces variables : 0.765273. Ce resultat ne suffit pas a valider un usage prospectif.
Les frequences DCI utilisent le referentiel complet selon le sujet ; un nouveau contexte exige un comptage fige et versionne.
Les dosages complexes et manquants sont remplaces par 0, avec perte d'information et unites heterogenes.
Les ecarts princeps/generiques ne disparaissent pas necessairement apres suppression de generique : reports/F8-equite.json.
Le test a servi aux comparaisons imposees ; prevoir validation externe, temporelle, et revue metier avant tout usage reel.
Les donnees datent de 2014 et ne representent pas l'etat courant du remboursement.

## Deploiement et suivi
Registre MLflow : remboursement-rf ; alias production restaure sur v1 en C5.
Recharger le modele lors d'un changement d'alias. Services uniquement en localhost.
Flux Prefect : reentrainement-medicaments, controles qualite puis explicabilite avant enregistrement staging.

## Reproductibilite
params.yaml, requirements.txt fige, dvc.yaml/dvc.lock, tags donnees-v1 et donnees-v2.
Les recherches AutoML limitees en temps ne sont pas garanties identiques bit a bit.

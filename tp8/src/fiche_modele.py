import json
from pathlib import Path
import pandas as pd

met = json.loads(Path('reports/metrics.json').read_text())
fair = pd.read_csv('reports/equite.csv', index_col=0)
ebm = json.loads(Path('reports/ebm.json').read_text())
card = f'''# Fiche modele - detection de fraude, foret TP3 / TP8

## Usage prevu
Signaler une transaction pour verification humaine. Fournir une raison comprehensible,
un moyen de contester la decision et, si possible, un contrefactuel realisable.

## Usages exclus
Blocage definitif automatique sans revue humaine. Octroi de credit. Usage sur de vraies
transactions sans validation externe, calibration et examen du cadre applicable.

## Donnees et reproductibilite
Jeu synthetique transactions.csv : 5000 transactions ; {met['taux_fraude']:.2%} de fraudes.
Variables disponibles a la decision : montant, anciennete, freq_24h, nuit.
Decoupage fixe random_state=42 : {met['n_train']} entrainement / {met['n_test']} test.
Foret recreee avec les parametres TP3 (300 arbres, profondeur 12, graine 42).
L'ancien modele est conserve a part ; il n'est pas ecrase dans le TP3.
Python {met['python']}, scikit-learn {met['sklearn']}.
SHA256 donnees : {met['data_sha256']}
SHA256 modele : {met['model_sha256']}

## Performances mesurees
F1 : {met['f1']:.4f} ; precision : {met['precision']:.4f} ; rappel : {met['rappel']:.4f}.
Ces valeurs sont issues de l'execution locale, pas recopiees du sujet.

## Explicabilite
SHAP TreeExplainer pour la classe fraude, avec verification de l'additivite en probabilite.
Permutation F1, PDP/ICE, LIME sur cinq graines et deux tailles de voisinage.
Les explications decrivent le modele et ne prouvent pas un lien causal.

## Equite : groupes A/B fictifs
Taux de fausses alertes A : {fair.loc['A','fausses_alertes']:.2%} ; B : {fair.loc['B','fausses_alertes']:.2%}.
Le groupe B est artificiellement correle a une faible anciennete. L'absence de la variable
groupe dans les entrees ne garantit pas l'absence de disparites via une variable proxy.
Suivre les fausses alertes, avec le rappel et les effectifs par groupe.

## Alternatives interpretables
Logistique sur log10(montant) : voir logs/lisibles.log pour le F1 mesure.
EBM additif : F1 {ebm['f1']:.4f}. Comparer calibration, erreurs par groupe et cout metier
avant toute selection d'un modele de production.

## Limites connues
- Donnees synthetiques, 4 variables : aucune validation bancaire reelle.
- Un seul decoupage aleatoire ; pas de validation temporelle ni d'intervalle de confiance.
- Seuil 0.5 non optimise pour les couts des erreurs ; probabilites non calibrees.
- LIME peut changer de signe selon la graine et la taille du voisinage.
- PDP et contrefactuels peuvent explorer des combinaisons rares ou irrealisables.
- Anciennete n'est pas une action immediate ; fractionner un paiement n'est pas un conseil.
- L'accord global d'un substitut masque ses erreurs sur la classe fraude minoritaire.
- Les groupes fictifs ne constituent pas un audit sur une population reelle.
- Les garde-fous ne remplacent pas la tracabilite temporelle des variables : meme une
  variable autorisee peut contenir une fuite.
- Les versions des bibliotheques peuvent modifier legerement les resultats.

## Revue
Auteur : Laribi Taha. Execution : 29 octobre 2026. Revue prevue : 29 avril 2027.
Statut : exercice pedagogique ; a valider par le metier avant un usage reel.
'''
Path('MODEL_CARD.md').write_text(card, encoding='utf-8')
print('Fiche modele completee avec les mesures locales')

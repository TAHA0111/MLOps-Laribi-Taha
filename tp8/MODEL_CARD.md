# Fiche modele - detection de fraude, foret TP3 / TP8

## Usage prevu
Signaler une transaction pour verification humaine. Fournir une raison comprehensible,
un moyen de contester la decision et, si possible, un contrefactuel realisable.

## Usages exclus
Blocage definitif automatique sans revue humaine. Octroi de credit. Usage sur de vraies
transactions sans validation externe, calibration et examen du cadre applicable.

## Donnees et reproductibilite
Jeu synthetique transactions.csv : 5000 transactions ; 11.36% de fraudes.
Variables disponibles a la decision : montant, anciennete, freq_24h, nuit.
Decoupage fixe random_state=42 : 3750 entrainement / 1250 test.
Foret recreee avec les parametres TP3 (300 arbres, profondeur 12, graine 42).
L'ancien modele est conserve a part ; il n'est pas ecrase dans le TP3.
Python 3.11.9, scikit-learn 1.9.1.
SHA256 donnees : cf81ca30a17e6db0dc69bbe89d2b7f97710dd0dba3feaad1b35daacb16deb997
SHA256 modele : 107c9318a2d50c42b1001570717822139c6c9629a763ae2f2ded9b6d8a49054b

## Performances mesurees
F1 : 0.8636 ; precision : 0.8769 ; rappel : 0.8507.
Ces valeurs sont issues de l'execution locale, pas recopiees du sujet.

## Explicabilite
SHAP TreeExplainer pour la classe fraude, avec verification de l'additivite en probabilite.
Permutation F1, PDP/ICE, LIME sur cinq graines et deux tailles de voisinage.
Les explications decrivent le modele et ne prouvent pas un lien causal.

## Equite : groupes A/B fictifs
Taux de fausses alertes A : 1.08% ; B : 2.13%.
Le groupe B est artificiellement correle a une faible anciennete. L'absence de la variable
groupe dans les entrees ne garantit pas l'absence de disparites via une variable proxy.
Suivre les fausses alertes, avec le rappel et les effectifs par groupe.

## Alternatives interpretables
Logistique sur log10(montant) : voir logs/lisibles.log pour le F1 mesure.
EBM additif : F1 0.8538. Comparer calibration, erreurs par groupe et cout metier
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

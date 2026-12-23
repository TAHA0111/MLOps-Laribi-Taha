# Fiche modèle — parc Internet global ANRT

## Usage

Estimer le nombre d'abonnements au prochain trimestre pour une analyse du marché national. La cible ne compte pas des individus et ne décrit pas un opérateur particulier. Aucune décision sur une personne n'est produite.

## Données

Source : ANRT, jeu « Parc de l'Internet », ODbL. Publication acquise le 7 décembre 2026. Empreinte du classeur : `196113aa5ef3add6bb428923630d2ad44b3fac21cfc300315e1c2628d9f0c8ad`.

83 trimestres complets de 2006Q1 à 2026Q3. Colonne Q, valeurs multipliées par 1 000. La colonne FTTH possède une autre unité et n'est pas ajoutée implicitement à la cible. Les absences dans les autres séries ne sont pas transformées en zéros.

## Protocole

- Variables calculées uniquement sur le passé : niveau, quatre variations, moyenne et saison du trimestre prévu.
- Validation expanding-window : 2021Q4–2024Q3, 12 prévisions.
- Test terminal : 2024Q4–2026Q3, 8 prévisions, exclusivement pour le candidat choisi sur validation.
- Candidats : dernière valeur, dérive linéaire, croissance du même trimestre un an avant, Ridge à trois pénalités, forêt peu profonde et histogram boosting.
- Réajustement du candidat retenu sur l'historique complet après évaluation.
- Benchmarks FLAML/H2O/Orange à origine fixe : résultats séparés, pas de classement mélangeant les protocoles.

## Première version

Le champion est la **référence saisonnière**, une règle déterministe. Les candidats appris sont entraînés et journalisés ; ils ne sont pas servis tant qu'ils ne justifient pas leur complexité.

| Mesure | Valeur |
|---|---:|
| MAE validation | 421 993 abonnements |
| MAE test | 351 740 abonnements |
| RMSE test | 442 141 abonnements |
| MASE test | 0,453 |
| MAE dernière valeur sur le même test | 1 411 875 abonnements |
| Gain face à cette référence | 75,1 % |

La MASE utilise l'écart absolu moyen entre observations successives dans le passé de chaque origine. Les chiffres précis et les erreurs par trimestre figurent dans `reports/evaluation.json`.

La prévision 2026Q4 vaut 42 362 000 abonnements, avec une bande indicative 41 821 000–42 903 000. La bande est le quantile 80 % des erreurs absolues de validation, appliqué symétriquement ; ce n'est ni une garantie de couverture ni un intervalle calibré pour toutes les périodes.

## Explications et limites

La baisse prévue à T4 reprend la variation négative de T4 un an plus tôt. Le projet ne prétend pas identifier sa cause économique. SHAP et LIME sont réservés aux candidats appris ; la règle saisonnière est expliquée directement.

Les séries sont corrélées dans le temps et le nombre effectif d'observations est faible. La publication courante peut réviser les valeurs anciennes : ce backtest sur la dernière version des données ne remplace pas un backtest sur archives de publications. Les nouvelles acquisitions commencent à constituer cet historique de versions.

Le test terminal a été consulté pour établir cette première version. Les réexécutions du même protocole pour vérifier DVC/MLflow ne créent pas de preuves supplémentaires. Les prochains choix d'algorithmes doivent utiliser validation et évaluation prospective sur de nouvelles publications.

Pas de groupes protégés dans cette série nationale ; aucune mesure d'équité individuelle n'est revendiquée. Les contraintes de monotonie et les contrefactuels actionnables des exemples bancaires ne seraient pas justifiés ici. Un scénario statistique n'est pas une intervention causale sur les abonnements.

## Surveillance

Disponibilité, latence, erreurs HTTP, fraîcheur de la source, révisions historiques et arrivée de nouvelles cibles. Une dérive de variables ne déclenche pas seule une promotion. La qualité réelle n'est mesurable qu'à publication de la cible du trimestre prévu.

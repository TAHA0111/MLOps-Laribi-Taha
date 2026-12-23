# MLOps — Laribi Taha

Travaux pratiques (TP1 à TP11), TP de synthèse et projet Maroc Connect. La présentation finale inclut la partie mobile Android et a été réalisée par **Laribi Taha et Oullaha Youssef**.

## Présentation finale

[Maroc Connect — soutenance (33 diapositives, PPTX)](presentation/Maroc_Connect_Soutenance.pptx)

## Travaux pratiques

| TP | Thème | Sources |
| --- | --- | --- |
| 1 | Découverte de la boîte à outils MLOps | [TP1](tp1/tp-mlops/) |
| 2 | Pipeline MLOps | [TP2](tp2/tp-mlops/) |
| 3 | Enregistrement et registre MLflow | [TP3](tp3/) |
| 4 | Versioning des données et pipeline DVC | [TP4](tp4/) |
| 5 | Workflows visuels KNIME et Orange | [TP5](tp5/) |
| 6 | AutoML avec H2O et FLAML | [TP6](tp6/tp-mlops/) |
| 7 | Orchestration Prefect et Node-RED | [TP7](tp7/) |
| 8 | Explicabilité et XAI | [TP8](tp8/) |
| 9 | Docker et Kubernetes | [TP9](tp9/) |
| 10 | Déploiement et sécurité d'une API REST | [TP10](tp10/tp10-api/) |
| 11 | Applications web Flask/Django et mobile Expo | [TP11](tp11-projet/) |
| Synthèse | Projet médicaments | [Synthèse](tp-synthese/) |
| Synthèse 2 | Projet remboursement des médicaments | [Synthèse 2](tp-synthese-2/) |

## Projet Maroc Connect

Prévision du parc Internet marocain à l'aide d'une chaîne MLOps reproductible (DVC, MLflow, Prefect, Docker, Kubernetes, FastAPI, Django et React Native/Expo). Consulter le [guide technique](maroc-connect/README.md) et le [guide de l'application mobile](maroc-connect/mobile/README.md).

## Reproduction

Les TP1 à TP7 s'appuient sur des transactions bancaires synthétiques créées par `donnees.py` (créer les sous-dossiers `data`, `models` et `reports` avant exécution, selon le TP). Les petites données synthétiques et les pointeurs DVC utiles sont conservés. Les modèles sérialisés et caches DVC/MLflow, environnements virtuels, bases locales et secrets sont à recréer localement. Pour TP4 et TP7, régénérer le jeu de données avec `python donnees.py` puis `dvc add data/transactions.csv` avant `dvc repro`. Les pointeurs DVC d'origine documentent les versions utilisées pendant les TP.

Pour TP8–TP11, les modes de reproduction et versions de dépendances figurent dans leurs README respectifs. Le modèle de fraude est issu du TP3 ; réentraîner/exporter le modèle avant de le fournir aux API des TP9, TP10 et TP11. Les tests sont destinés aux services locaux. Les paramètres et certificats de démonstration sont générés par les scripts d'installation. Les sources des applications peuvent être consultées indépendamment des artefacts générés.

Pour Maroc Connect, lancer l'acquisition officielle, le pipeline DVC et la promotion selon son README avant de construire les services. Le dépôt est une sélection des sources du travail réalisé pour la remise universitaire.

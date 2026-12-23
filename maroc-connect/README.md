# Maroc Connect

Prévision à un trimestre du parc Internet global marocain, avec une chaîne MLOps reproductible. Source : [ANRT / data.gov.ma](https://www.data.gov.ma/data/fr/dataset/parc-de-l-internet-2006-2022), licence ODbL. Auteur : Laribi Taha.

## Résultat initial

Le classeur contient 83 trimestres consécutifs, de 2006Q1 à 2026Q3. Le champ Q représente le parc global **en milliers d'abonnements**, converti en abonnements dans le pipeline. Le dernier parc observé est de 44 306 000 abonnements.

La référence saisonnière gagne la comparaison de validation devant les modèles appris. Son erreur moyenne sur le test terminal est de **351 740 abonnements**, contre **1 411 875** pour la dernière valeur connue, soit un gain de **75,1 %**. La première prévision de 2026Q4 est de **42 362 000 abonnements**. Cette estimation n'est pas encore vérifiable : la valeur réelle de ce trimestre n'était pas disponible dans la source acquise.

Les modèles Ridge, forêt et boosting sont réellement entraînés et conservés dans MLflow. Le meilleur candidat est servi, même quand une règle simple gagne. Aucun seuil n'est abaissé pour faire passer un modèle appris. Les benchmarks AutoML et low-code sont distincts du registre de promotion.

## Démarrage Windows

Pour relancer la démonstration déjà installée sur ce poste et ouvrir ses interfaces :

```powershell
./scripts/start-all.ps1 -OpenPages
```

Cette commande démarre Docker Compose, MLflow, Prefect et son serveur de tâches, Flask, Expo web, H2O Flow, le transfert de port Kubernetes, KNIME et Orange. Elle conserve le modèle promu et écrit les résultats des contrôles HTTP dans `reports/services-status.json`. Les prérequis et les images doivent déjà être installés ; la procédure ci-dessous sert à l'installation initiale.

Python 3.11, Git et Docker Desktop en mode Linux. Les versions Python sont verrouillées dans `uv.lock`.

```powershell
cd maroc-connect
./scripts/bootstrap.ps1 -Install
$env:PATH = (Join-Path (Get-Location) '.venv/Scripts') + ';' + $env:PATH
python -m maroc_connect.cli acquire
python -m dvc repro
python -m maroc_connect.cli promote
./scripts/local.ps1 start
```

Tableau de bord : http://127.0.0.1:8001. L'API écoute sur http://127.0.0.1:8000. Les secrets locaux sont générés dans `.env`, jamais intégrés au navigateur, à l'image ou à Git. La documentation Swagger est désactivée par défaut ; `ENABLE_DOCS=true` l'active pour une démonstration locale.

```powershell
./scripts/local.ps1 check
.venv/Scripts/python.exe scripts/smoke.py
./scripts/local.ps1 stop
```

`stop` conserve les volumes. Ne supprimer les volumes que pour une remise à zéro délibérée.

## Organisation

| Dossier / fichier | Rôle |
|---|---|
| `src/maroc_connect/data.py` | Acquisition, provenance, schéma, unités et continuité |
| `model.py`, `training.py` | Variables historiques, comparaison, registre et promotion |
| `serving.py`, `api.py` | Chargement contrôlé, prévision, authentification et métriques |
| `flow.py`, `dvc.yaml` | Orchestration Prefect et DAG DVC |
| `web/` | Django : tableau de bord et historique persistant |
| `web_flask/`, `mobile/` | Prototype Flask et client React Native / Expo |
| `workflows/` | Node-RED, Orange et exports pour les outils low-code |
| `deploy/k8s/` | Déploiement répliqué, sondes, ressources, HPA et réseau |
| `reports/` | Mesures produites par les exécutions, sans résultats inventés |
| `docs/` | Architecture, protocole, exploitation et couverture des TP |

## Protocole et réentraînement

La validation utilise 12 origines glissantes, puis les 8 derniers trimestres servent au test terminal du candidat sélectionné. À chaque origine, le modèle est ajusté exclusivement sur le passé. La MASE emploie un dénominateur calculé sur la fenêtre d'entraînement correspondante.

Le test n'est pas une source d'optimisation. Toute évolution d'algorithme après consultation de ses résultats doit être signalée et évaluée prospectivement sur de nouvelles publications. Les répétitions techniques pour vérifier le packaging ne constituent pas de nouveaux tests indépendants.

```powershell
python -m maroc_connect.cli acquire     # téléchargement ; inchangé => aucune réécriture
python -m dvc repro                    # candidat et rapport, sans promotion automatique
python -m maroc_connect.cli promote    # refuse un candidat sous les seuils
python -m maroc_connect.cli forecast
python -m maroc_connect.cli monitor
python -m maroc_connect.cli replay     # démo chronologique limitée à la validation
python -m dvc push                     # stockage local de démonstration
```

Une modification des données ou des paramètres invalide une promotion préparée auparavant. L'API charge une version immuable au démarrage ; une promotion locale nécessite reconstruction de l'image et mise à jour du déploiement. Elle ne recharge pas silencieusement le modèle à chaque requête.

## Kubernetes local

```powershell
./scripts/kubernetes.ps1 deploy
./scripts/kubernetes.ps1 forward       # terminal dédié, port 8080
.venv/Scripts/python.exe scripts/smoke.py --url http://127.0.0.1:8080
./scripts/kubernetes.ps1 scale
```

Le script utilise un kubeconfig et un cluster `maroc-connect` dédiés. metrics-server et le HPA sont désormais installés et vérifiés : le nombre de répliques varie de 2 à 6 selon la charge CPU, puis revient à 2. Le test stabilisé a effectué 24 832 requêtes internes `/ready` sans erreur ; le premier essai avec six erreurs reste conservé séparément. La politique Redis a également été testée : un autre pod est bloqué et l'API conserve son accès. Ces preuves concernent ce cluster local, pas un SLA public. Voir `reports/hpa-validation.json`, `reports/network-policy-validation.json` et `docs/RUNBOOK.md` pour les conditions, notamment la variante TLS locale de metrics-server.

## Interfaces pédagogiques

```powershell
python scripts/benchmarks.py flaml
python scripts/benchmarks.py h2o        # nécessite extra h2o et Java compatible
python scripts/export_lowcode.py
python -m maroc_connect.cli explain
./scripts/local.ps1 ops                # MLflow 5000, Prefect 4200, Node-RED 1880
python -m maroc_connect.flow           # enregistre et sert le workflow Prefect
```

Les serveurs de contrôle sont liés à localhost. Node-RED attend `PREFECT_DEPLOYMENT_ID` ; il demande une exécution Prefect et ne promeut pas le résultat. Voir `docs/TP-COVERAGE.md` pour Orange, KNIME et les adaptations du TP8.

Dans la livraison locale, MLflow et Prefect tournent dans l'environnement Python du poste pour conserver le même registre et le même cache que l'entraînement. Node-RED tourne dans Docker et accède à Prefect via `host.docker.internal`. Le bouton de déclenchement a été vérifié jusqu'à l'état `COMPLETED`.

## Limites et passage en production

Il s'agit d'abonnements et non de personnes uniques. Le petit historique, la saisonnalité, les ruptures de marché et les révisions de la source limitent la prévision. Les backtests utilisent le fichier révisé courant ; ils ne reconstituent pas les publications historiques disponibles à chaque date. La bande affichée est indicative et n'a pas de garantie de couverture future.

Docker Compose fournit une démonstration persistante avec SQLite pour Django. Pour plusieurs réplicas web, configurer PostgreSQL (prévu par les paramètres Django), gérer les secrets, provisionner TLS et un registre privé, remplacer le stockage DVC local par un stockage objet durable et tester restauration et montée en charge. Les artefacts pickle/joblib ne doivent être chargés que depuis le pipeline de confiance.

Le fichier `reports/validation-status.json`, lorsqu'il est présent, distingue les vérifications effectuées des configurations seulement préparées. Aucun hébergement public ni service cloud payant n'est créé par le projet.

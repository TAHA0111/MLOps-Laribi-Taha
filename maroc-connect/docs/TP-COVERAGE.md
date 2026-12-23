# Couverture des onze TP

Les exemples bancaires des énoncés sont adaptés à une régression temporelle. Une technologie d'exploration n'est pas ajoutée à l'API de production si elle n'y apporte rien.

| TP | Mise en œuvre | Preuve / commande |
|---|---|---|
| 1 | Environnement isolé, Git, premières expériences | `pyproject.toml`, `uv.lock`, dépôt dédié |
| 2 | Étapes indépendantes, paramètres, contrôle qualité | `dvc.yaml`, `training.quality_gate`, tests |
| 3 | Runs parent/enfants, modèles avec signature, registre, alias | `training.track`, base MLflow et artefacts |
| 4 | Source versionnée, DAG, cache, remote et push | `.dvc`, `parc_internet.xlsx.dvc`, `dvc.lock` |
| 5 | Modèle manuel, FLAML, Orange et workflow KNIME natif exécutés | `scripts/benchmarks.py`, `.ows`, `.knwf`, exports train/validation |
| 6 | H2O AutoML à budget limité, export binaire | `scripts/benchmarks.py h2o`, rapport si exécution réussie |
| 7 | Prefect, tâches observables et retries ; Node-RED | `src/maroc_connect/flow.py`, `workflows/node-red.json` |
| 8 | Explication du champion ; SHAP/LIME/PDP et permutation sur candidat appris ; EBM | `explain`, `scripts/xai_candidate.py` et rapports |
| 9 | Docker, kind, réplication, réparation, rollout/rollback, HPA et isolation Redis vérifiés | `compose.yaml`, `deploy/k8s`, `reports/hpa-validation.json`, `reports/network-policy-validation.json` |
| 10 | FastAPI, validation stricte, clé, quota Redis, métriques et tests HTTP | `api.py`, tests et `scripts/smoke.py` |
| 11 | Flask local vérifié, Django via API avec historique, React Native/Expo web | `web_flask`, `web`, `mobile`, `reports/flask-validation.json` |

Le statut d'exécution réel est dans `reports/validation-status.json`. La présence d'un fichier de configuration n'est pas présentée comme une exécution réussie.

## Orange

Le workflow `workflows/maroc-connect.ows` a deux entrées distinctes : `train.tab` et `validation.tab`. La cible `growth` est continue. Utiliser Test and Score en mode **Test on test data**, jamais une partition aléatoire ou une validation croisée standard sur cette série.

Les chemins ont été configurés sur ce poste ; après déplacement du projet, sélectionner à nouveau les deux fichiers. `scripts/orange_workflow.py`, exécuté avec un environnement Orange3, les reconstruit. Le 9 décembre 2026, l'interface a confirmé le mode « Test on test data », 58 lignes d'entraînement, 12 de validation et une MAE de **592 536,556**. Le benchmark utilise désormais le learner natif du widget (graine 0), avec les mêmes réglages que l'interface. L'ancien résultat Python avec graine 42 est conservé dans `reports/benchmark-orange-seed42.json`. La version des réglages est enregistrée pour éviter une migration incorrecte du mode de validation. Une autre installation reste à vérifier.

## KNIME : workflow natif exécuté et ouvert dans l'interface

`workflows/maroc-connect.knwf` contient le workflow et ses données. Le dossier source est `workflows/knime/MarocConnect`. Il a été exécuté dans KNIME 5.8.5, puis importé dans l'interface : les sept nœuds sont exécutés et la vue **Statistics** du Numeric Scorer a été ouverte et vérifiée.

Le flux comporte deux File Reader natifs (legacy, libellés `deprecated` dans cette version), Random Forest Learner (Regression), Random Forest Predictor, Numeric Scorer et deux CSV Writer. Le modèle contient 120 arbres, une profondeur maximale de 3 et une graine 42 ; la cible `growth` reste numérique. Les 58 lignes train et les 12 lignes de validation sont identiques, empreintes comprises, aux exports communs. Le test terminal est exclu.

Résultat natif : MAE **795 497,713** et RMSE **905 812,286** abonnements sur la validation 2021Q4–2024Q3. Le protocole est à origine fixe, distinct du backtest expanding-window principal. Aucune promotion du champion n'est effectuée. Les exports sont `results/predictions.csv` et `results/metrics.csv` dans le workflow ; `scripts/validate_knime.py` recalcule les scores, vérifie les entrées et les sept états `EXECUTED`, puis produit `reports/benchmark-knime.json`.

```powershell
./scripts/knime.ps1 open     # ouvre l'espace local contenant MarocConnect
./scripts/knime.ps1 run      # fermer l'interface KNIME avant le mode batch
./scripts/knime.ps1 export   # exporte le workflow avec données et résultats
```

Pour importer sur un autre poste : **File > Import KNIME Workflow > Select file**, sélectionner `.knwf`, puis **Finish**. Ouvrir MarocConnect, faire un clic droit sur Numeric Scorer et choisir **View: Statistics**. Les entrées sont relatives au workflow et les données nécessaires sont incluses. Une régression linéaire supplémentaire reste une extension possible ; elle n'est pas déclarée exécutée.

L'installation portable locale est dans `.storage/tools/knime-5.8.5`, hors Git et hors image Docker. Son archive provient de `https://download.knime.com/analytics-platform/win/knime_5.8.5.win32.win32.x86_64.zip`, SHA-256 `c9d26eba56472c7d7d96de9a4e051d64a42d5ff504abb5ce8672ff489bbf6d6b`. La structure des paramètres natifs a été étudiée à partir de l'exemple public [9. Random Forest Regression](https://nodepit.com/workflow/com.knime.hub%2FUsers%2Fraksharawat%2FPublic%2Fproject%2F9.%20Random%20Forest%20Regression), puis adaptée au découpage temporel du projet ; ses données et sa partition aléatoire ne sont pas utilisées.

## Flask : prototype local vérifié

Le client de test Flask et une requête HTTP réelle ont confirmé HTTP 200, le trimestre `2026Q4` et la valeur `42 362 000`. Le serveur de démonstration est accessible sur `http://127.0.0.1:5001/` ; il charge directement l'artefact local. Django reste l'interface principale passant par l'API séparée.

```powershell
.venv/Scripts/python.exe -m flask --app web_flask.app run --host 127.0.0.1 --port 5001
```

Le serveur Flask est réservé à la démonstration locale. Le rapport est `reports/flask-validation.json`.

## XAI : ce qui s'applique et ce qui ne s'applique pas

- Champion saisonnier : explication exacte par la variation du même trimestre un an avant. Pas de SHAP décoratif.
- Candidat appris : SHAP explique la croissance estimée, séparément de l'addition mécanique du dernier niveau ; LIME est répété avec plusieurs graines ; PDP et permutation sont accompagnés de leur limite sur des variables corrélées.
- EBM : candidat interprétable, évalué uniquement en validation, sans promotion implicite.
- Contrefactuels : modifier rétrospectivement un historique ne constitue pas une action possible pour un utilisateur. Les scénarios doivent rester descriptifs.
- Monotonie : aucune contrainte économique justifiée n'est imposée artificiellement.
- Équité / Fairlearn : aucune donnée individuelle ou groupe protégé dans la série nationale. Une mesure d'équité bancaire ne peut pas être recopiée honnêtement sur ce problème.

## Mobile

```powershell
cd mobile
npm ci
npm run web
```

Démo web : `http://127.0.0.1:8082`, origine autorisée dans Compose. La clé locale est saisie à la session et n'est pas embarquée dans le bundle. Une compilation web ne vaut pas une validation sur un appareil Android/iOS réel.

Une application Android installable est également disponible dans `output/mobile/Maroc_Connect.apk`. Elle embarque le client Expo Web issu de React Native dans une WebView Android. Le pont Android utilise les routes protégées de FastAPI. Les tests sur l’émulateur Android ont confirmé la consultation de la copie locale, l’historique de 83 observations, le refus d’une mauvaise clé et la prédiction en direct de 42 362 000 abonnements. Voir `reports/mobile-android-validation.json`, `reports/mobile-web-validation.json` et `mobile/README.md`. Le test sur un téléphone physique reste à réaliser.

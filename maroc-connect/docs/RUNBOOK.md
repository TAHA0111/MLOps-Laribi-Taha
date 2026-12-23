# Exploitation

## Ouvrir toute la démonstration locale

Depuis la racine `maroc-connect`, exécuter `./scripts/start-all.ps1 -OpenPages`. Le script réutilise les services déjà lancés et n'effectue ni nouvel entraînement principal ni promotion. Il suppose l'installation locale et le déploiement Kubernetes dédié déjà réalisés.

| Interface | Adresse locale |
|---|---|
| Tableau de bord Django | http://127.0.0.1:8001/ |
| API Docker / Kubernetes | http://127.0.0.1:8000/ready · http://127.0.0.1:8080/ready |
| MLflow | http://127.0.0.1:5000/ |
| Prefect | http://127.0.0.1:4200/ |
| Node-RED | http://127.0.0.1:1880/ |
| Flask | http://127.0.0.1:5001/ |
| Expo web | http://127.0.0.1:8082/ |
| H2O Flow | http://127.0.0.1:55001/ |

Expo utilise l'export web statique existant ; après modification du client, le reconstruire avec `npm.cmd run export` dans `mobile`. Il ne s'agit pas d'une validation sur téléphone physique. H2O recharge le binaire du benchmark existant et vérifie son score sans relancer AutoML. Les traces sont dans `logs/`, les contrôles HTTP dans `reports/services-status.json` et la relecture H2O dans `reports/h2o-demo-status.json`. KNIME et Orange s'ouvrent comme applications Windows.

## Diagnostic

```powershell
docker compose ps
docker compose logs --tail 80 api web redis
./scripts/kubernetes.ps1 status
```

L'API refuse de démarrer sans clé d'au moins 24 caractères, sans modèle promu ou si l'empreinte ne correspond pas. `GET /health` vérifie la vie du processus ; `GET /ready` confirme le modèle chargé. `/metrics` exige une clé et reste interne.

## Nouvelle publication

1. Acquérir le fichier et vérifier `reports/data-audit.json` ; conserver la source, l'unité et l'empreinte.
2. Exécuter `dvc repro`. Les tâches inchangées sont récupérées du cache.
3. Examiner comparaison, erreurs par trimestre, changements de source et règle d'acceptation. Un seuil échoué ne doit pas être contourné sans justification métier documentée.
4. Exécuter `promote`, construire une image avec un tag unique, tester en staging et relever la version retournée par l'API.
5. Publier l'image dans le registre retenu, déployer son digest, attendre le rollout puis exécuter le smoke test.
6. Sauvegarder code, pointeurs DVC, données distantes, rapports, registre et image de release.

## Retour arrière

Le rollback du pointeur local (`python -m maroc_connect.cli rollback`) prépare une reconstruction. Il ne modifie pas les pods déjà en service. Pour un incident en production, remettre en service l'image précédente avec `kubectl rollout undo` dans le contexte dédié, puis vérifier `/ready`, la version et une prévision.

Ne pas mélanger rollback d'image, alias MLflow et pointeur local. Les trois références doivent être réconciliées dans le compte rendu d'incident ; les processus en service restent liés à l'image qu'ils ont démarrée.

## Stockage DVC

Le remote `.storage/dvc` permet une démo autonome sur ce poste et n'est pas une sauvegarde indépendante. Pour un stockage objet :

```powershell
dvc remote add production s3://VOTRE-BUCKET/maroc-connect
dvc remote modify production endpointurl https://VOTRE-STOCKAGE
dvc push -r production
```

Mettre les identifiants dans le gestionnaire de secrets ou la configuration locale ignorée par Git, jamais dans un fichier versionné. Tester `dvc pull` dans une copie isolée avant de considérer le stockage opérationnel.

Les releases immuables sont suivies par `models/releases.dvc` (`dvc add models/releases` après promotion, puis `dvc push`). Les pointeurs locaux `models/current.json` et `models/previous.json`, ainsi que la base et les artefacts MLflow, doivent être sauvegardés ensemble. Sur un autre poste, les URI du registre local d'origine ne sont pas portables : restaurer le registre ou relancer `dvc repro --force evaluate` pour créer une nouvelle exécution locale avant promotion. Un cache DVC restauré ne reconstruit pas les effets de bord du registre MLflow.

## Autoscaling et accès réseau locaux

Le cluster `kind-maroc-connect` dispose maintenant de metrics-server 0.9.1, du HPA `api` (2 à 6 répliques, cible CPU 70 % des requests, fenêtre de stabilisation de descente 120 s) et de la politique `redis-internal`.

```powershell
$env:KUBECONFIG = Join-Path (Get-Location) 'kubeconfig-local'
kubectl -n maroc-connect get hpa -w
kubectl -n maroc-connect top pods
```

Le nombre de pods peut donc varier : une ancienne observation de trois répliques n'est pas un nombre fixe à attendre après l'activation du HPA. Une commande de scale manuel est susceptible d'être remplacée par la prochaine décision du HPA.

La variante `deploy/k8s/metrics-server/kind-local.yaml` ajoute `--kubelet-insecure-tls` uniquement pour le laboratoire kind et son certificat kubelet. Le manifeste officiel non modifié et sa provenance sont conservés à côté. Pour un cluster de production, utiliser des certificats kubelet valides et la configuration de confiance correspondante ; cette variante locale n'est pas un modèle de configuration TLS de production.

La politique Redis a été testée avec des connexions TCP neuves : le client non autorisé obtenait PONG avant application, puis un timeout après application ; un véritable pod API conserve PONG. Le rapport est `reports/network-policy-validation.json`. Le support a donc été vérifié sur ce cluster précis, sans remplacement de son réseau. Le script `scripts/network_policy_demo.py` refuse de retirer une politique déjà active uniquement pour recréer une baseline.

Le test HPA `scripts/hpa_demo.py` utilise une charge bornée de 150 s, 12 clients et la route interne `/ready`. Il contrôle la montée, le retour au minimum et les erreurs HTTP. Il ne mesure pas un SLA public ni le débit d'inférence. `reports/hpa-validation-first.json` conserve le premier essai avec six erreurs pendant un départ non stabilisé ; le rapport courant est `reports/hpa-validation.json`. Les essais et leurs conditions doivent rester distingués.

## Arrêt et ressources

`docker compose down` arrête la démo sans effacer les volumes. Le cluster kind est indépendant ; sa suppression détruirait ses ressources locales. Le script de démarrage ne supprime aucun cluster de TP et utilise `kubeconfig-local`.

Le profil `ops` est facultatif : MLflow, Prefect et Node-RED consomment des ressources supplémentaires. Les données ne publiant pas quotidiennement, vérifier la source régulièrement et n'entraîner que si DVC détecte une dépendance changée.

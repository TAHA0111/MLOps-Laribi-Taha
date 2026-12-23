# Architecture et décisions

## Flux

```mermaid
flowchart LR
  ANRT[Catalogue CKAN ANRT] --> Raw[Classeur et provenance]
  Raw --> DVC[DVC : prepare → select → evaluate]
  Prefect[Prefect] --> DVC
  NodeRED[Node-RED] --> Prefect
  DVC --> MLflow[MLflow : runs, signatures, registre]
  MLflow --> Gate[Qualité + revue de promotion]
  Gate --> Image[Image API versionnée]
  Image --> K8s[Kubernetes : API répliquée]
  Django[Django : interface et historique] --> K8s
  Mobile[React Native] --> K8s
  K8s --> Redis[Quota Redis partagé]
```

## Décisions

1. **Une série nationale et un horizon.** Le parc global Q est suffisant pour une première application. Aucune jointure de population ou d'indicateur contemporain ne peut introduire la valeur future à prédire.
2. **Apprentissage de la croissance.** Le niveau est reconstruit avec le dernier parc connu. La saisonnalité est une référence explicite ; les arbres ne sont pas supposés extrapoler le niveau brut.
3. **DVC possède le DAG, Prefect l'exécute.** Pas de deuxième implémentation des étapes métier. Acquisition indépendante, avec contrôle du contenu et métadonnées de provenance.
4. **Entraînement hors API.** Aucun endpoint ne lance de processus coûteux. La configuration Node-RED ne fait que demander une exécution à Prefect.
5. **Promotion distincte de l'entraînement.** Un candidat sous les seuils est refusé. Une revue technique est nécessaire avant une image de release ; la CI ne publie rien implicitement.
6. **Artefact immuable par processus.** Le modèle est chargé une fois au démarrage et contrôlé par SHA-256. Kubernetes remplace les pods pour changer de version. Les fichiers joblib/pickle restent réservés au pipeline de confiance ; le hash n'est pas une signature d'authenticité.
7. **Calcul sans état, stockage persistant.** API réplicable ; quota Redis commun. Historique web SQLite pour la démo locale, PostgreSQL pour répliquer Django. MLflow et DVC nécessitent des stockages sauvegardés.
8. **Budget modeste.** Les recherches AutoML sont plafonnées. Aucun GPU, aucune infrastructure Kafka/Spark ou feature store distribuée n'est nécessaire pour 83 trimestres.

## Chemin vers la production

- Registre d'images : tags de release uniques puis digest dans les manifestes ; conserver la dernière image saine.
- TLS au point d'entrée ; `/metrics`, `/health` et les interfaces de contrôle ne sont pas routés publiquement par l'exemple Ingress.
- Clés distinctes par application ou passerelle d'identité ; la clé partagée actuelle convient à une démonstration, pas à l'identification individuelle d'utilisateurs.
- Quotas Redis, ressources réservées, sondes distinctes, `maxUnavailable: 0`, PDB et délais d'arrêt contrôlés.
- HPA avec metrics-server ; valider les métriques avant de prétendre à une montée en charge automatique.
- CNI appliquant les politiques réseau ; un YAML présent ne prouve pas que le réseau applique sa règle.
- Stockage objet versionné pour DVC/MLflow, PostgreSQL géré et tests de restauration.
- Le client mobile de démonstration demande une clé à la session et ne la persiste pas. Pour une distribution publique, employer une authentification utilisateur et des jetons courts, pas une clé de service embarquée.

## Surface locale

Ports hôte liés à `127.0.0.1` uniquement. L'application est accessible depuis ce poste. Un téléphone réel exige une adresse réseau joignable, HTTPS et une configuration explicite ; aucun accès LAN ou public n'est ouvert automatiquement.

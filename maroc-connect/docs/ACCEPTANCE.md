# Vérification de la première version

## Données

- Le classeur ANRT original est conservé et son SHA-256 est contrôlé avant préparation.
- La série Q compte 83 trimestres, sans doublon ni trou, avec conversion explicite des milliers.
- Les révisions de la source sont signalées ; aucune archive de publication historique n'est inventée.

## Modèle

- La sélection ne voit pas les 8 derniers trimestres ; un test automatique modifie des valeurs futures et vérifie que les prévisions antérieures restent identiques.
- La référence saisonnière est retenue sur validation, avec les métriques exactes enregistrées.
- Les modèles appris et les explications sont disponibles pour étude ; ils ne remplacent pas implicitement le champion.
- Le modèle et ses dépendances sont liés aux empreintes du code, du classeur et du verrouillage d'environnement.

## Service

- Cas 200 / 401 / 409 / 413 / 422 / 429 couverts par les tests selon leur contrat.
- Contrôle de l'intégrité de l'artefact, refus des chemins extérieurs, retour à une version précédente.
- Smoke tests réels dans Docker et Kubernetes : même prévision, même version, requêtes concurrentes.
- Tableau de bord contrôlé dans le navigateur, enregistrement d'une prévision confirmé.
- Compilation web Expo réussie ; un appareil mobile physique n'est pas simulé.

## Infrastructure

- API et web construites avec le verrouillage d'environnement ; secrets absents du contexte Docker.
- Deux puis trois réplicas Kubernetes, remplacement de pod, rollout et rollback sous trafic interne.
- 240 réponses readiness réussies et aucune erreur dans le premier test de résilience.
- Le HPA, TLS public et l'application des NetworkPolicies requièrent leurs composants réels avant validation en production.

## Vérifications restantes avant un service public

- Définir le domaine, l'hébergement, le budget, les identités des utilisateurs et le gestionnaire de secrets.
- Provisionner PostgreSQL, le stockage objet, la sauvegarde et le registre d'images ; tester une restauration.
- Configurer TLS et les protections du point d'entrée ; vérifier le réseau et la montée en charge avec un trafic représentatif.
- Observer au moins une nouvelle publication ANRT pour mesurer la qualité prospective.
- Ouvrir le workflow Orange et réaliser le parcours KNIME sur les postes pédagogiques ; tester le client sur téléphone si requis.

Ces points ne bloquent pas la démonstration locale. Ils empêchent de qualifier cette démonstration de service public déjà exploité en production.

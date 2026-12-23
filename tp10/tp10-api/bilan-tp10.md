# TP10 · Bilan

Laribi Taha · Windows PowerShell

## Mesures (étapes 6 et 7)

| Scénario | Requêtes | Clients | req/s | Médiane (ms) | p95 (ms) |
| --- | --- | --- | --- | --- | --- |
| Modèle chargé une fois | 200 | 1 | 19,13 | 50,60 | 79,59 |
| Modèle rechargé à chaque appel | 200 | 1 | 7,12 | 132,19 | 206,17 |
| 1 processus Uvicorn | 400 | 20 | 18,60 | 988,84 | 1593,12 |
| 2 processus Uvicorn | 400 | 20 | 34,88 | 559,22 | 920,86 |

Le rechargement multiplie la latence médiane par **2,61**. Avec deux processus, le débit mesuré vaut **1,88 fois** celui d’un processus. Le p95 est le 95e centile des durées de réponse. Chaque réponse mesurée a confirmé la probabilité de 0,8899.

## Sécurité (étapes 9 à 16)

| Pratique | Attaque | Brouillon / image mauvaise | API / image sécurisée |
| --- | --- | --- | --- |
| 1. HTTPS | Relais TCP | Clé admin et transaction en clair. | Octets TLS. Prédiction 200 via le relais. |
| 2. Clé d’API | Dictionnaire | Clé admin trouvée au 11e essai. | 14 réponses 401. Aucune clé trouvée. |
| 3. Secrets | Code et image | Clé admin dans le code. Clé factice visible dans docker history et printenv. | Clé fournie au démarrage. Absente de l’historique et de l’image. |
| 4. Validation | Six entrées piégées | 3 réponses 200, 3 réponses 500. | 6 réponses 422 avant l’inférence. |
| 5. Débit | 100 requêtes | 100 réponses 200. | 60 réponses 200, 40 réponses 429. Retry-After fourni. |
| 6. Erreurs | montant = abc | 500, trace de 6112 caractères. Debug coupé, 500 générique de 21 caractères. | 422 avec le champ et la raison. |
| 7. Privilèges | touch dans models/ | root crée modele_pirate.pkl. | app reçoit Permission denied. |
| 8. Journal | Lecture des traces | Clé et transaction inscrites dans le journal. | ID, version, probabilité, durée. Rejets 401, 422 et 429 visibles. |

La fenêtre de débit a été vidée en redémarrant le serveur avant la série de 100 appels. Les conteneurs de test et l’image vulnérable ont été supprimés. L’image locale `fraude-api:securisee` est conservée.

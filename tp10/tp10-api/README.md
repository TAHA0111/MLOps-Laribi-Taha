# TP10 · Construire, déployer et sécuriser l’API REST du modèle

Laribi Taha · MLOps · Windows PowerShell

Le modèle est celui du TP9, issu du TP3. Pour la transaction de Mme Benali, les variantes fonctionnelles renvoient `fraude: true` et `probabilite: 0.8899`.

## Rejouer le TP

Depuis `tp10-api`, avec Python 3.11 et Docker Desktop en mode conteneurs Linux.

```powershell
python -m venv .venv
$py = ".\.venv\Scripts\python.exe"
& $py -m pip install -r requirements-tp.txt
& $py .\executer.py tout
```

Les modes `ab`, `securite` et `docker` rejouent chacun un groupe d’expériences. Le script vérifie les réponses, conserve les sorties dans `logs/` et arrête les processus et conteneurs qu’il a lancés. Il conserve l’image locale `fraude-api:securisee`.

| Port local | Service |
| --- | --- |
| 5000 | Flask |
| 8100 | FastAPI, API versionnée ou test avec deux workers |
| 8001 | Version lente puis brouillon vulnérable |
| 8443 | API sécurisée en HTTPS |
| 9001 et 9443 | Relais d’observation HTTP et HTTPS |
| 8081 et 8082 | Comparaison des permissions dans Docker |

Le port 8100 laisse le port 8000 disponible pour la démonstration du TP9. Dans les images Docker, Uvicorn écoute sur le port 8000. Le banc mesure quatre séries HTTP sur le même modèle et vérifie la probabilité de chaque réponse.

## Lancer l’API sécurisée en HTTPS

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py .\preparer.py
& $py -m uvicorn api.main_securisee:app --host 127.0.0.1 --port 8443 --env-file .env --ssl-certfile certs/server.pem --ssl-keyfile certs/server.key
```

Dans un second terminal, depuis `tp10-api`.

```powershell
$py = ".\.venv\Scripts\python.exe"
& $py .\appel.py GET https://127.0.0.1:8443/health
$env:API_KEY = ((Get-Content .env -Raw).Trim() -split '=', 2)[1]
& $py .\appel.py POST https://127.0.0.1:8443/v1/predict
Remove-Item Env:API_KEY
```

`preparer.py` crée une clé aléatoire et un certificat signé par une autorité locale. Le client vérifie le certificat avec `certs/client.pem`. La clé et le dossier `certs` sont ignorés par Git et Docker.

## Réutiliser l’image Docker

```powershell
docker build -t fraude-api:securisee .
docker run --rm --name tp10-securisee -p 127.0.0.1:8082:8000 --env-file .env fraude-api:securisee
```

Ce lancement sert en HTTP sur la boucle locale pour la démonstration Docker de l’étape 15. Le test TLS utilise l’instance HTTPS dédiée sur le port 8443. Les scripts d’attaque sont réservés au laboratoire local. La correction de l’affichage des traces se rejoue avec `BROUILLON_DEBUG=0`.

## Livrables

- `bilan-tp10.md` contient les mesures et la comparaison des huit pratiques.
- `captures/` présente les transcriptions des quatre expériences demandées.
- `logs/` conserve les mesures JSON et les sorties d’exécution.
- `Compte_rendu_TP10_Laribi_Taha.pdf` répond aux neuf questions.

# TP11 - Applications web et mobile de detection de fraude

Parcours choisi : **React Native / Expo**, verifie dans un navigateur (port 8081).
Le dossier Flutter `app_fraude/` preexistant est conserve, mais ne fait pas partie du parcours rendu.
Le modele provient de `../tp10/tp10-api/models/model.pkl`, sans reentrainement.

## Installation Windows PowerShell

Prerequis : Python 3.11 ou 3.12, Node.js 22+, Docker Desktop pour la partie D.
Depuis ce dossier :

```powershell
.\scripts\installer.ps1
```

Le script installe Python et npm, initialise `api/.env` a partir de `.env.example`
et applique les migrations Django. Django 5.2 est utilise pour rester compatible
avec le Python 3.11 installe. Pandas 2.3.3 correspond a l'environnement du modele du TP10.

## Lancer les applications

Ouvrir un terminal PowerShell par service, depuis `tp11-projet` :

```powershell
.\scripts\lancer.ps1 api
.\scripts\lancer.ps1 flask
.\scripts\lancer.ps1 django
.\scripts\lancer.ps1 mobile
```

| Service | Adresse | Fonction |
|---|---|---|
| API | http://localhost:8000/docs | Contrat interactif et prediction |
| Flask v2 | http://localhost:5000 | Modele charge dans le site |
| Django | http://localhost:8080 | Appel API et historique SQLite |
| Expo web | http://localhost:8081 | Application mobile a quatre etats |
| Admin | http://localhost:8080/admin/ | Historique avec reference de l'API |

Flask v1 pedagogique : arreter Flask v2 puis `.\scripts\lancer.ps1 flask-v1`.
Cette version accepte volontairement -5 et montre pourquoi valider les donnees.
Flask v2 fonctionne meme si l'API est arretee ; il importe uniquement le schema de
validation partage, jamais le serveur ou sa cle.

Administrateur : `& .\.venv\Scripts\python.exe web_django\manage.py createsuperuser`.
Le compte de demonstration prepare pour les captures est indique dans
`admin-local.txt`, fichier local ignore par Git et exclu de l'archive.
Sur une nouvelle machine, creer son propre compte.

## API conteneurisee

Arreter le serveur uvicorn avant de publier le meme port :

```powershell
docker build -t fraude-api:tp11 api
docker run -d --name fraude-tp11 -p 8000:8000 --env-file api/.env fraude-api:tp11
docker logs fraude-tp11
```

L'image tourne sans root. `.env` et ses secrets sont exclus du contexte Docker.
Pour arreter : `docker stop fraude-tp11` ; pour reprendre : `docker start fraude-tp11`.
Pour retirer uniquement le conteneur de ce TP : `docker rm -f fraude-tp11`.

## Configuration et adresses

`api/.env` contient `API_KEY`, `ORIGINES_WEB` et `LIMITE_PAR_MINUTE`.
Les origines sont explicites : `http://localhost:8081,http://localhost:8082`.
Redemarrer l'API apres toute modification. `127.0.0.1` est une origine differente
de `localhost` : ouvrir Expo avec l'adresse exacte indiquee ou ajouter l'origine.
Django lit le meme fichier ; `API_URL` peut remplacer l'adresse du service.

La configuration mobile est dans `app_mobile/src/config.js`. La cle embarquee
est celle de demonstration du TP ; elle est publique. Pour un telephone sur le
meme Wi-Fi, avant `npm run start` dans `app_mobile/` :

```powershell
$env:EXPO_PUBLIC_API_URL = 'http://IP_DU_POSTE:8000'
npm.cmd start
```

Scanner le QR code avec Expo Go. IP Wi-Fi observee pendant la realisation :
`172.20.10.2` (a verifier avec `ipconfig`, elle peut changer).
Android emule : `http://10.0.2.2:8000`. Navigateur du poste : `http://localhost:8000`.
Le test mode avion necessite un vrai telephone ; il est hors du parcours navigateur.
La publication et l'APK sont des bonus, non realises. En production : HTTPS,
authentification utilisateur et configuration native sans HTTP en clair.

## Contrat

`POST /v1/predict` avec `Content-Type: application/json` et `X-API-Key`.

| Entree | Type | Domaine |
|---|---|---|
| montant | nombre fini | 0 < montant <= 1 000 000 MAD |
| anciennete | entier | 0 a 600 mois |
| freq_24h | entier | 0 a 500 operations |
| nuit | entier | 0 ou 1 |

Champs inconnus refuses. Formulaires web : montant >= 0,01 MAD (centime, comme
dans l'enonce) ; le contrat API accepte tout montant strictement positif.
Flask v2 partage les bornes de l'API et controle egalement les types entiers.
Reponse : `{fraude: bool, probabilite: float, version_modele: str, id_requete: str}`.
Codes : 200 succes ; 401 cle absente/invalide ; 422 donnees invalides ; 429 debit depasse.
`/health` est public ; `/v1/model-info` est protege. Limite : 60 appels par minute,
en memoire, par instance avec une seule cle (un seul worker pour ce TP).

Mme Benali : `(1800, 30, 4, 1)` -> fraude probable, probabilite **0.8899**, modele **1.0.0**.

## Verification reproductible

```powershell
& .\.venv\Scripts\python.exe -m pytest tests -q
& .\.venv\Scripts\python.exe web_django\manage.py test fraude
& .\.venv\Scripts\python.exe api\verifier_cors.py
```

Dans `app_mobile/` :

```powershell
npm.cmd run lint
npm.cmd run typecheck
npm.cmd test
npm.cmd exec -- expo export --platform web
```

Les cinq essais reels de la couche service necessitent l'API active et, dans un
autre terminal, `.\scripts\lancer.ps1 muet`. Puis, depuis `app_mobile/` :

```powershell
node --no-warnings essai.mjs
```

`scripts/captures.cjs` automatise les scenarios dans Chrome avec Playwright,
enregistre de vraies captures et `logs/validation-navigateur.json`. Installer
Playwright dans un environnement de verification et definir `PLAYWRIGHT_MODULE`
si necessaire. Il demarre et arrete ses serveurs ; les ports du tableau doivent
etre libres. Preparer les fichiers statiques avec `expo export` et l'admin avec
`python scripts/preparer_admin.py`. Pour la variante conteneur : definir
`TP11_DOCKER=1` et creer au prealable le conteneur `fraude-tp11`.

## Livrables

- `bilan-tp11.md` : contrat, resultats, plan de tests et references reelles.
- `compte-rendu.md` et `Compte_rendu_TP11_Laribi_Taha.pdf` : explications et dix reponses.
- `captures/` : sites, administration et etats de l'application.
- `logs/` : preuves textuelles et resultats de validation.
- `scripts/` : installation, lancements, generation du rapport et captures.

Les fichiers `.env`, la base SQLite, les identifiants admin, les caches,
`node_modules` et les builds ne sont pas suivis dans Git ni inclus dans le rendu.

Documentation utilisee : [Expo SDK 58](https://docs.expo.dev/versions/v58.0.0/),
[Django 5.2 - formulaires](https://docs.djangoproject.com/en/5.2/topics/forms/),
[React Native - TextInput](https://reactnative.dev/docs/textinput).

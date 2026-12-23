# TP9 · Déploiement du modèle de fraude

Laribi Taha · MLOps · Windows PowerShell

Le dossier `fraude-api/` contient l’API FastAPI, le modèle du TP8 issu du TP3, le Dockerfile et les deux manifestes Kubernetes. Le modèle est chargé une fois au démarrage avec scikit-learn 1.9.1.

## Rejouer les expériences

Depuis le dossier `tp9`, avec Docker Desktop démarré en mode conteneurs Linux et `kubectl` disponible.

```powershell
# Si kind n’est pas installé
winget install --exact --id Kubernetes.kind
# Rouvrir PowerShell après l’installation

# Vérification du modèle avec l’environnement déjà utilisé pour le TP8
& ..\tp8\.venv\Scripts\python.exe .\executer.py local

python .\executer.py premiers-conteneurs
python .\executer.py docker
python .\executer.py cluster
python .\executer.py kubernetes
python .\executer.py comparaison
python .\executer.py nettoyer
```

Le script utilise un kubeconfig dédié dans `.tools/` et le contexte `kind-tp-mlops`. Le nom de cluster `tp-mlops` doit être disponible lors de sa création. Le test Docker utilise le port local 8000 et le tunnel Kubernetes le port local 8080. Les variantes de l’image sont construites dans des copies temporaires du code. La commande facultative `comparaison` rejoue la mise à jour sans `preStop`. La dernière commande supprime le cluster du TP et les images de démonstration 2.0 et 2.1. L’image `fraude-api:1.0` est conservée.

Pour utiliser seulement l’API après le TP, depuis `fraude-api/` :

```powershell
docker build -t fraude-api:1.0 .
docker run --rm -p 127.0.0.1:8000:8000 fraude-api:1.0
```

Dans un autre terminal :

```powershell
$benali = '{"montant":1800,"anciennete":30,"freq_24h":4,"nuit":1}'
Invoke-RestMethod -Method Post -Uri http://localhost:8000/predict -ContentType application/json -Body $benali
```

Swagger UI est accessible sur `http://localhost:8000/docs`.

## Livrables

- `Compte_rendu_TP09_Laribi_Taha.pdf` contient les réponses aux huit questions et le tableau des résultats.
- `captures/` contient les images des réponses HTTP et des sorties `kubectl get pods` avant et après la suppression, réalisées à partir des traces de l’exécution.
- `logs/09-cache-bon.txt` et `logs/09-cache-mauvais.txt` contiennent les builds mesurés après modification.
- `logs/18-client.txt` et `logs/19-client.txt` contiennent les réponses pendant la mise à jour et la panne. `logs/19-rollback.txt` contient le diagnostic et le retour arrière.
- `logs/mesure-locale.json`, `logs/mesures-docker.json` et `logs/mesures-kubernetes.json` récapitulent les mesures.

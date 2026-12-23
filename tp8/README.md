# TP8 - Techniques XAI

Dossier autonome de Laribi Taha. Les scripts reprennent les 15 etapes du sujet.
Les resultats du compte rendu doivent provenir des executions locales conservees dans `logs/`.

## Installation et reproduction

Depuis ce dossier, dans PowerShell :

```powershell
.\.venv\Scripts\Activate.ps1
python executer.py
python src/fiche_modele.py
```

Le jeu de donnees d'origine est copie de `tp1/tp-mlops/data/transactions.csv`.
La copie de travail des TP recents avait des montants modifies : elle est conservee
separement dans `data/transactions_tp7.csv` et n'est pas utilisee pour le cas du cours.
Le modele est recree avec
300 arbres, profondeur 12 et random_state=42, sur le decoupage 75/25 sans stratification
de l'enonce. L'ancien pickle est conserve separement, sans modification du TP3.
Les versions exactes sont dans `requirements-lock.txt` et les empreintes dans `reports/metrics.json`.

## Partie B

```powershell
python src/orange_xai.py
python src/h2o_xai.py
$env:PREFECT_API_URL='http://127.0.0.1:4200/api'
python src/flow_xai.py
# Le refus suivant est attendu : le code de sortie doit etre non nul.
python src/flow_xai.py models/model_fuite.pkl data/transactions_fuite.csv
python flow_mlops.py
python src/journaliser.py
```

Le flux `flow_mlops.py` est une adaptation autonome du flux TP7 : il recree la foret,
evalue F1, effectue le controle XAI, puis seulement journalise une notification locale.
Aucun message n'est envoye a un tiers. Il ne modifie pas le projet TP7 original.

H2O doit ecouter sur 55000 (54321 refuse sur ce poste), MLflow sur 5000 et Prefect sur 4200.
Java 11 est utilise pour H2O : Java 17 rencontre ici un probleme de sockets internes
(`Unable to establish loopback connection`). H2O est lie a 127.0.0.1 avec
`-ip 127.0.0.1 -web_ip 127.0.0.1`.
MLflow et Prefect utilisent l'environnement existant `C:/Users/Nitro V 15/tp-mlops/.venv` ;
ses versions sont conservees dans `requirements-services-lock.txt`.
Sur Windows, XGBoost natif H2O peut etre indisponible : le script choisit alors le meilleur
GBM de la meme recherche AutoML et le signale dans les sorties. Les valeurs XGBoost du sujet
ne doivent pas etre presentees comme des mesures locales.

## Artefacts

- `src/` : calculs et explications.
- `reports/` : graphiques, tableaux et sorties structurees.
- `logs/` : sorties completes des executions.
- `workflows/explication-tp8.ows` : workflow Orange.
- `captures/` : vues Orange reellement rendues.
- `MODEL_CARD.md` : fiche modele completee avec les mesures locales.
- `Compte_rendu_TP8_Laribi_Taha.pdf` : compte rendu final.

Les contrefactuels decrivent des changements de prediction du modele ; ils ne sont
ni une garantie d'acceptation bancaire ni une demonstration causale.

"""Configuration et serialisation partagees ; aucune graine de secours."""
from pathlib import Path
import hashlib
import json
import os
import numpy as np
import yaml

ROOT = Path(__file__).resolve().parents[1]
FEATURES = ['ppv', 'ph', 'prix_br', 'ecart_br', 'dosage', 'generique',
            'nb_meme_dci', 'injectable', 'comprime']
RAW_COLUMNS = ['CODE', 'NOM', 'DCI1', 'DOSAGE1', 'UNITE_DOSAGE1', 'FORME',
               'PRESENTATION', 'PPV', 'PH', 'PRIX_BR', 'PRINCEPS_GENERIQUE',
               'TAUX_REMBOURSEMENT']

def config():
    return yaml.safe_load((ROOT / 'params.yaml').read_text(encoding='utf-8-sig'))

def seed():
    c = config()['identite']
    if c['matricule'] is None or c['graine'] is None:
        raise ValueError('Matricule requis : renseigner identite.matricule et ses 4 derniers chiffres dans identite.graine.')
    if int(str(c['matricule'])[-4:]) != int(c['graine']):
        raise ValueError('La graine doit correspondre aux 4 derniers chiffres du matricule.')
    return int(c['graine'])

def dump(path, value):
    path = ROOT / path
    path.parent.mkdir(parents=True, exist_ok=True)
    def convert(obj):
        if isinstance(obj, np.generic): return obj.item()
        if isinstance(obj, np.ndarray): return obj.tolist()
        if isinstance(obj, Path): return str(obj)
        raise TypeError(type(obj).__name__)
    path.write_text(json.dumps(value, ensure_ascii=False, indent=2, default=convert, allow_nan=False), encoding='utf-8')
    return value

def load(path):
    return json.loads((ROOT / path).read_text(encoding='utf-8-sig'))

def md5(path):
    return hashlib.md5(Path(path).read_bytes()).hexdigest()

def setup_tracking():
    import mlflow
    c = config()
    mlflow.set_tracking_uri(os.environ.get('MLFLOW_TRACKING_URI', c['mlflow']['tracking_uri']))
    mlflow.set_experiment(f"{c['mlflow']['experience_prefixe']}-{c['identite']['matricule']}")
    return mlflow

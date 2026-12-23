"""Seule implementation des neuf variables imposees, reutilisee partout."""
import argparse
import numpy as np
import pandas as pd
from sklearn.model_selection import train_test_split
from .common import ROOT, FEATURES, RAW_COLUMNS, config, seed, dump, md5

def validate_raw(df):
    missing = [c for c in RAW_COLUMNS if c not in df.columns]
    if missing:
        raise ValueError('Donnees non conformes : colonnes manquantes : ' + ', '.join(missing))
    if df.empty:
        raise ValueError('Donnees non conformes : fichier vide.')
    rates = df['TAUX_REMBOURSEMENT'].astype(str).str.strip()
    if not rates.isin(['0%', '70%']).all():
        raise ValueError('Donnees non conformes : taux inconnu ou manquant.')
    for col in ['PPV', 'PH', 'PRIX_BR']:
        values = pd.to_numeric(df[col], errors='coerce')
        if values.isna().any() or not np.isfinite(values).all() or (values < 0).any():
            raise ValueError(f'Donnees non conformes : {col} doit etre numerique, fini et positif ou nul.')
    return {'lignes': len(df), 'colonnes': len(df.columns), 'regles': ['schema complet', 'taux 0% ou 70%', 'prix numeriques finis >= 0']}

def read_raw(path=None):
    return pd.read_excel(path or ROOT / config()['donnees']['fichier'], engine='openpyxl')

def prepare_features(df, dci_counts=None):
    """Aucun acces au taux : il ne sert qu'a target().

    Pendant le TP, les frequences sont celles du referentiel complet de la
    version courante, comme impose. En inference brute, fournir les comptes
    sauvegardes a l'entrainement ; DCI inconnue -> une presentation.
    """
    x = pd.DataFrame(index=df.index)
    for raw, name in [('PPV', 'ppv'), ('PH', 'ph'), ('PRIX_BR', 'prix_br')]:
        x[name] = pd.to_numeric(df[raw], errors='raise').astype('float64')
    x['ecart_br'] = x['ppv'] - x['prix_br']
    x['dosage'] = pd.to_numeric(df['DOSAGE1'], errors='coerce').fillna(0).astype('float64')
    x['generique'] = df['PRINCEPS_GENERIQUE'].astype(str).str.strip().eq('G').astype('int64')
    dci = df['DCI1'].fillna('<DCI_MANQUANTE>').astype(str)
    counts = dci.value_counts().to_dict() if dci_counts is None else dci_counts
    x['nb_meme_dci'] = dci.map(counts).fillna(1).astype('int64')
    forme = df['FORME'].fillna('').astype(str)
    x['injectable'] = forme.str.contains('INJECT', regex=False).astype('int64')
    x['comprime'] = forme.str.startswith('COMPRIME').astype('int64')
    return x[FEATURES]

def target(df):
    return df['TAUX_REMBOURSEMENT'].astype(str).str.strip().eq('0%').astype('int64').rename(config()['donnees']['cible'])

def split(df):
    c = config()
    x, y = prepare_features(df), target(df)
    return train_test_split(x, y, test_size=c['preparation']['test_size'], random_state=seed(),
                            stratify=y if c['preparation']['stratify'] else None)

def run():
    c = config()
    df = read_raw()
    validation = validate_raw(df)
    xt, xv, yt, yv = split(df)
    out = ROOT / 'data/prepare'
    out.mkdir(parents=True, exist_ok=True)
    xt.assign(non_rembourse=yt).to_csv(out / 'train.csv', index_label='ligne_source')
    xv.assign(non_rembourse=yv).to_csv(out / 'test.csv', index_label='ligne_source')
    counts = df['DCI1'].fillna('<DCI_MANQUANTE>').astype(str).value_counts().to_dict()
    dump('data/prepare/dci_counts.json', counts)
    return dump('reports/pipeline/preparation.json', {**validation, 'md5': md5(ROOT / c['donnees']['fichier']),
          'graine': seed(), 'train': len(xt), 'test': len(xv), 'taux_global': float(target(df).mean()), 'taux_test': float(yv.mean())})

if __name__ == '__main__':
    print(run())

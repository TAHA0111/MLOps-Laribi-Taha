"""Telechargement officiel et controles du fichier source (ne l'ecrase jamais)."""
import shutil
import requests
from .common import ROOT, config, md5, dump
from .prepare import read_raw, validate_raw

def run():
    c = config()
    for folder in ['data/brut', 'reports/reponses', 'reports/figures', 'reports/captures',
                   'reports/commandes', 'models', 'flows', 'nodered', 'orange', 'tests', '.local', 'logs']:
        (ROOT / folder).mkdir(parents=True, exist_ok=True)
    response = requests.get('https://www.data.gov.ma/data/api/3/action/package_show', params={'id':'referentiel-des-medicaments'}, timeout=90)
    response.raise_for_status()
    metadata = response.json()['result']
    dump('reports/source-portail.json', metadata)
    resource = next(r for r in metadata['resources'] if r['format'].upper() == 'XLSX')
    path = ROOT / c['donnees']['fichier']
    if not path.exists():
        response = requests.get(resource['url'], timeout=120)
        response.raise_for_status()
        path.write_bytes(response.content)
    if path.stat().st_size != c['donnees']['taille_v1'] or md5(path) != c['donnees']['md5_v1']:
        raise ValueError('Le fichier source ne correspond pas a la version attendue par le TP ; aucun remplacement automatique.')
    shutil.copy2(path, ROOT / '.local/source-v1.xlsx')
    df = read_raw(path)
    validate_raw(df)
    return dump('reports/source-integrite.json', {'taille_octets': path.stat().st_size, 'md5': md5(path),
                'licence': metadata['license_title'], 'fiche_modifiee': metadata['metadata_modified'],
                'ressource_modifiee': resource['last_modified'], 'url': resource['url'],
                'lignes': len(df), 'colonnes': len(df.columns)})

if __name__ == '__main__':
    print(run())

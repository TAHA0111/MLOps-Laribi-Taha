"""Archive uniquement les fichiers suivis par Git, sans secrets ni dependances."""
import subprocess
import zipfile
from pathlib import Path

racine = Path(__file__).resolve().parents[1]
git = 'git'
fichiers = subprocess.check_output([git, '-C', str(racine), 'ls-files', '-z']).decode('utf-8').split('\0')
sortie = racine.parent / 'Livrable_TP11_Laribi_Taha.zip'
exclus = {'.env', '.env.local', 'db.sqlite3', 'admin-local.txt', 'node_modules', '.venv', '.git', 'dist', 'build'}
with zipfile.ZipFile(sortie, 'w', zipfile.ZIP_DEFLATED) as archive:
    for nom in filter(None, fichiers):
        chemin = Path(nom)
        assert not (set(chemin.parts) & exclus), nom
        archive.write(racine / chemin, str(Path('tp11-projet') / chemin))
with zipfile.ZipFile(sortie) as archive:
    assert archive.testzip() is None
    assert len(archive.namelist()) == len(list(filter(None, fichiers)))
print(f'Archive valide : {sortie} ({sortie.stat().st_size:,} octets)')

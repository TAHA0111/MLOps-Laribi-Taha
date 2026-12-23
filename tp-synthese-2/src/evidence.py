"""Preuves reproductibles : commandes reelles, sorties et commits sans antidatage."""
import os
import subprocess
import sys
from datetime import datetime
from zoneinfo import ZoneInfo
from .common import ROOT, config, dump

def command(args, filename, check=True, env=None):
    settings = os.environ.copy()
    settings['PATH'] = str(ROOT / '.venv/Scripts') + os.pathsep + settings['PATH']
    settings['PYTHONIOENCODING'] = 'utf-8'
    settings['PYTHONUTF8'] = '1'
    settings['DVC_NO_ANALYTICS'] = '1'
    settings['MLFLOW_ENABLE_SYSTEM_METRICS_LOGGING'] = 'false'
    if env: settings.update(env)
    result = subprocess.run([str(a) for a in args], cwd=ROOT, env=settings, capture_output=True, text=True, encoding='utf-8', errors='replace')
    path = ROOT / 'reports/commandes' / filename
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text('$ ' + subprocess.list2cmdline([str(a) for a in args]) + '\n\n' + result.stdout + result.stderr + f'\nCODE_SORTIE={result.returncode}\n', encoding='utf-8')
    print(f'{filename}: code={result.returncode}', flush=True)
    if check and result.returncode:
        raise RuntimeError(path.read_text(encoding='utf-8')[-6000:])
    return result

def git(*args):
    return subprocess.run(['git', *args], cwd=ROOT, check=True, capture_output=True, text=True, encoding='utf-8', errors='replace').stdout

def commit(question, message):
    git('add', '--all')
    if git('status', '--porcelain').strip():
        git('commit', '-m', f'{question}: {message}')

def answer(question, text, proofs=(), figures=(), do_commit=True):
    dump(f'reports/reponses/{question}.json', {
        'question': question, 'reponse': text, 'preuves': list(proofs), 'figures': list(figures),
        'horodatage': datetime.now(ZoneInfo('Africa/Casablanca')).isoformat()})
    if do_commit: commit(question, text.split('\n')[0][:100])

def initialize_git():
    if not (ROOT / '.git').exists():
        subprocess.run(['git', 'init', '-b', 'main'], cwd=ROOT, check=True)
    git('config', 'user.name', config()['identite']['nom'])
    git('config', 'user.email', f"etudiant-{config()['identite']['matricule']}@example.invalid")

if __name__ == '__main__':
    initialize_git()

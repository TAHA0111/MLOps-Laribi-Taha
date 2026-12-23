"""Demarrage local, journalise et arret cible des seuls processus de ce projet."""
import argparse
import json
import os
import socket
import subprocess
import sys
import time
import requests
from .common import ROOT, config, dump, load, setup_tracking

def listening(port):
    with socket.socket() as sock:
        return sock.connect_ex(('127.0.0.1', port)) == 0

def start(name, args, port, env=None):
    state_path = ROOT / '.local/services.json'
    state = load('.local/services.json') if state_path.exists() else {}
    if listening(port):
        if name in state and state[name]['port'] == port:
            return state[name]
        raise RuntimeError(f'Port {port} occupe par un service non gere : aucun arret automatique.')
    settings = os.environ.copy()
    settings['PATH'] = str(ROOT / '.venv/Scripts') + os.pathsep + settings['PATH']
    settings['PYTHONUTF8'] = '1'
    settings['MLFLOW_TRACKING_URI'] = config()['mlflow']['tracking_uri']
    settings['PREFECT_HOME'] = str(ROOT / '.prefect')
    settings['PREFECT_API_URL'] = 'http://127.0.0.1:4200/api'
    settings['PREFECT_SERVER_ANALYTICS_ENABLED'] = 'false'
    settings['PREFECT_SERVER_SERVICES_TELEMETRY_ENABLED'] = 'false'
    settings['DO_NOT_TRACK'] = '1'
    if env: settings.update(env)
    (ROOT / 'logs').mkdir(exist_ok=True)
    output = open(ROOT / f'logs/{name}.log', 'ab')
    flags = subprocess.CREATE_NO_WINDOW if os.name == 'nt' else 0
    proc = subprocess.Popen([str(a) for a in args], cwd=ROOT, env=settings, stdout=output, stderr=subprocess.STDOUT, creationflags=flags)
    output.close()
    state[name] = {'pid': proc.pid, 'port': port, 'commande': [str(a) for a in args]}
    dump('.local/services.json', state)
    for _ in range(120):
        if listening(port): return state[name]
        if proc.poll() is not None:
            raise RuntimeError((ROOT / f'logs/{name}.log').read_text(encoding='utf-8', errors='replace')[-6000:])
        time.sleep(1)
    raise TimeoutError(f'{name} ne repond pas ; voir logs/{name}.log')

def main(which):
    c = config()
    if which == 'mlflow':
        return start('mlflow', [sys.executable, '-m', 'mlflow', 'server', '--backend-store-uri', 'sqlite:///mlflow.db',
                     '--default-artifact-root', str(ROOT / 'mlartifacts'), '--host', c['services']['host'], '--port', c['services']['mlflow']], c['services']['mlflow'])
    if which == 'prefect':
        return start('prefect', [sys.executable, '-m', 'prefect', 'server', 'start', '--host', c['services']['host'], '--port', c['services']['prefect']], c['services']['prefect'])
    if which in ('rf', 'automl'):
        model = c['mlflow']['modele_' + which]
        setup_tracking()
        from mlflow.tracking import MlflowClient
        version = MlflowClient().get_model_version_by_alias(model, 'production').version
        # Start MLflow's supported scoring ASGI app in-process. On Windows,
        # the generated uvicorn.exe launcher can resolve to a global uv shim
        # and fail when the project path contains spaces.
        return start(which, [sys.executable, '-m', 'src.scoring_server',
                     f"models:/{model}/{version}", c['services']['host'], str(c['services'][which])], c['services'][which])
    raise ValueError(which)

if __name__ == '__main__':
    parser = argparse.ArgumentParser()
    parser.add_argument('service', choices=['mlflow', 'prefect', 'rf', 'automl'])
    print(main(parser.parse_args().service))

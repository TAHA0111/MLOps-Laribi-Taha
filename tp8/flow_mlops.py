"""Adaptation autonome du flux TP7: evaluation -> validation XAI -> notification."""
import json
from pathlib import Path
import subprocess
import sys
from prefect import flow, task, get_run_logger
from src.flow_xai import expliquer, controler

ROOT = Path(__file__).resolve().parent

@task(retries=2, retry_delay_seconds=10)
def rejouer_pipeline():
    subprocess.run([str(ROOT/'.venv/Scripts/python.exe'), 'src/preparer.py'], cwd=ROOT, check=True)

@task
def lire_metriques():
    return json.loads((ROOT/'reports/metrics.json').read_text())

@task
def valider(mets):
    if mets['f1'] < .82:
        raise ValueError(f"F1 {mets['f1']} < 0.82")
    get_run_logger().info('Validation F1 acceptee')

@task
def notifier(mets):
    get_run_logger().info(f"NOTIFICATION locale: modele valide F1={mets['f1']:.4f}, controle XAI accepte")

@flow(name='reentrainement-fraude-avec-xai', log_prints=True)
def reentrainement():
    rejouer_pipeline()
    mets = lire_metriques()
    valider(mets)
    controler(expliquer(str(ROOT/'models/model.pkl'), str(ROOT/'data/transactions.csv')))
    notifier(mets)

if __name__ == '__main__':
    reentrainement()

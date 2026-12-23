"""Prefect déclenche DVC : une seule définition du DAG de préparation/entraînement."""
import subprocess
import sys

from prefect import flow, task

from maroc_connect.common import ROOT, read_json
from maroc_connect.data import acquire


@task(retries=3, retry_delay_seconds=20)
def fetch():
    return acquire()


@task
def reproduce():
    subprocess.run([sys.executable, "-m", "dvc", "add", "data/raw/parc_internet.xlsx"], cwd=ROOT, check=True)
    subprocess.run([sys.executable, "-m", "dvc", "repro"], cwd=ROOT, check=True)
    report = read_json(ROOT / "reports/evaluation.json")
    if not report["gate"]["passed"]:
        raise ValueError("Candidat refusé : voir le rapport d'évaluation. Le service reste sur le champion.")
    return {"run_id": report["run_id"], "gate_passed": True, "status": "candidate_ready"}


@flow(name="maroc-connect-retraining", log_prints=True)
def retrain(force: bool = False):
    source = fetch()
    # DVC vérifie aussi le code et les paramètres même quand la source est inchangée.
    result = reproduce()
    return {**result, "source_changed": source["changed"], "force_requested": force}


if __name__ == "__main__":
    retrain.serve(name="anrt-weekly", cron="0 9 * * 1", tags=["anrt", "training"])

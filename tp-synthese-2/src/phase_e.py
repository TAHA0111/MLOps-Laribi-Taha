"""Flux Prefect local de preparation, entrainement, evaluation et audit."""
from prefect import flow, task

from .common import ROOT, config, dump
from .prepare import read_raw, split, prepare_features, target
from .train import estimator
from .evaluate import metrics, quality_gate
from .audit import explainability_gate


@task(name="lire-et-preparer", retries=2, retry_delay_seconds=2)
def prepare():
    df = read_raw()
    xt, xv, yt, yv = split(df)
    return xt, xv, yt, yv


@task(name="entrainer")
def train(xt, yt, depth=None):
    c = config()
    model = estimator(depth=depth).fit(xt, yt)
    return model


@task(name="evaluer-et-controler-qualite")
def evaluate(model, xv, yv):
    scores = metrics(model, xv, yv)
    quality_gate(scores)
    return scores


@task(name="audit-explicabilite")
def audit(model, xv, yv):
    return explainability_gate(model, xv, yv)


@flow(name="reentrainement-medicaments", log_prints=True)
def retraining(depth=None):
    xt, xv, yt, yv = prepare()
    model = train(xt, yt, depth)
    scores = evaluate(model, xv, yv)
    audit_result = audit(model, xv, yv)
    result = {"profondeur": depth or config()["modele"]["max_depth"],
              "metriques": scores, "audit": audit_result,
              "statut": "accepte-staging"}
    dump("reports/E1-flux-prefect.json", result)
    return result


if __name__ == "__main__":
    retraining()

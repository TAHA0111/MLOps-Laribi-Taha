"""Rejoue et journalise les expériences du TP9 avec Python et PowerShell."""

import argparse
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
from contextlib import contextmanager
from http.client import RemoteDisconnected
from pathlib import Path
from urllib.error import HTTPError, URLError
from urllib.request import Request, urlopen
from uuid import uuid4

ROOT = Path(__file__).resolve().parent
API = ROOT / "fraude-api"
LOGS = ROOT / "logs"
TOOLS = ROOT / ".tools"
CLUSTER = "tp-mlops"
IMAGE = "fraude-api:1.0"
LABEL = "app=fraude-api"
DOCKER = ["docker"]
KIND = [str(TOOLS / "kind.exe") if (TOOLS / "kind.exe").is_file() else "kind"]
KUBE = ["kubectl", "--kubeconfig", str(TOOLS / "kubeconfig"), "--context", f"kind-{CLUSTER}"]
BENALI = {"montant": 1800, "anciennete": 30, "freq_24h": 4, "nuit": 1}
ENV = dict(os.environ, BUILDKIT_PROGRESS="plain", PYTHONIOENCODING="utf-8")


def command(*args, log=None, cwd=API, check=True):
    result = subprocess.run(args, cwd=cwd, env=ENV, stdout=subprocess.PIPE,
                            stderr=subprocess.STDOUT, encoding="utf-8", errors="replace")
    output = result.stdout.strip()
    record = f"$ {subprocess.list2cmdline(args)}\n{output}"
    if log:
        with (LOGS / f"{log}.txt").open("a", encoding="utf-8") as stream:
            stream.write(record + "\n\n")
    print(record, flush=True)
    if check:
        result.check_returncode()
    return result


def reset_logs(*names):
    for name in names:
        (LOGS / f"{name}.txt").unlink(missing_ok=True)


def save(name, values):
    (LOGS / f"{name}.json").write_text(
        json.dumps(values, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )


def request(port, path, data=None):
    req = Request(f"http://127.0.0.1:{port}{path}",
                  json.dumps(data).encode() if data is not None else None,
                  {"Content-Type": "application/json"})
    with urlopen(req, timeout=3) as response:
        if path == "/docs":
            return response.status, "SwaggerUIBundle" in response.read().decode()
        return response.status, json.load(response)


def test_api(port, log):
    fin = time.monotonic() + 45
    while True:
        try:
            _, health = request(port, "/health")
            break
        except (URLError, TimeoutError, RemoteDisconnected, ConnectionResetError):
            if time.monotonic() > fin:
                raise
            time.sleep(0.5)
    status, prediction = request(port, "/predict", BENALI)
    assert health["statut"] == "ok" and health["version"] == "1.0", health
    assert prediction["probabilite"] == 0.8899 and prediction["fraude"], prediction
    result = {"health": health, "predict": prediction}
    lines = [f"GET  http://127.0.0.1:{port}/health -> 200", json.dumps(health),
             f"POST http://127.0.0.1:{port}/predict -> {status}",
             json.dumps(BENALI), json.dumps(prediction)]
    if port == 8000:
        invalid = {key: val for key, val in BENALI.items() if key != "nuit"}
        try:
            request(port, "/predict", invalid)
        except HTTPError as error:
            assert error.code == 422
            lines.append("POST /predict sans nuit -> 422")
        else:
            raise AssertionError("Le champ nuit doit être obligatoire.")
        docs_status, swagger = request(port, "/docs")
        assert docs_status == 200 and swagger
        lines.append("GET  /docs -> 200 (Swagger UI)")
        result.update(champ_manquant=422, docs=docs_status)
    trace = "\n".join(lines) + "\n"
    (LOGS / f"{log}.txt").write_text(trace, encoding="utf-8")
    print(trace, flush=True)
    return result


def premiers_conteneurs():
    log = "01-docker"
    reset_logs(log)
    command("python", "--version", log=log)
    command(*DOCKER, "version", "--format", "Docker Engine {{.Server.Version}}", log=log)
    command(*DOCKER, "run", "--rm", "python:3.12-slim", "python", "--version", log=log)
    command(*DOCKER, "run", "--rm", "python:3.12-slim", "python", "-c",
            "print('Bonjour depuis un conteneur')", log=log)
    command(*DOCKER, "run", "--name", "essai-tp9", "python:3.12-slim",
            "python", "--version", log=log)
    try:
        command(*DOCKER, "ps", log=log)
        command(*DOCKER, "ps", "-a", "--filter", "name=essai-tp9", log=log)
    finally:
        command(*DOCKER, "rm", "essai-tp9", log=log)
    command(*DOCKER, "image", "ls", "python", log=log)


def build(tag, log, cwd=API, dockerfile="Dockerfile"):
    debut = time.monotonic()
    command(*DOCKER, "build", "--progress", "plain", "-f", dockerfile,
            "-t", tag, ".", cwd=cwd, log=log)
    duree = round(time.monotonic() - debut, 2)
    with (LOGS / f"{log}.txt").open("a", encoding="utf-8") as stream:
        stream.write(f"Durée murale du build : {duree:.2f} s\n")
    return duree


def docker():
    reset_logs("06-build-v1", "08-conteneur", "09-cache-bon", "09-cache-mauvais-initial",
               "09-cache-mauvais", "10-portabilite")
    result = {"build_initial_s": build(IMAGE, "06-build-v1")}
    command(*DOCKER, "image", "ls", "fraude-api", log="06-build-v1")
    name = "fraude-tp9"
    command(*DOCKER, "run", "-d", "--name", name, "-p", "127.0.0.1:8000:8000", IMAGE,
            log="08-conteneur")
    try:
        command(*DOCKER, "ps", "--filter", f"name={name}", log="08-conteneur")
        result.update(test_api(8000, "07-prediction-docker"))
        command(*DOCKER, "logs", name, log="08-conteneur")
        command(*DOCKER, "exec", name, "python", "-c", "import sklearn; print(sklearn.__version__)",
                log="08-conteneur")
        command(*DOCKER, "exec", name, "ls", "/app", "/app/models", log="08-conteneur")
        command(*DOCKER, "stats", "--no-stream", name, log="08-conteneur")
    finally:
        command(*DOCKER, "stop", name, log="08-conteneur")
        command(*DOCKER, "ps", "-a", "--filter", f"name={name}", log="08-conteneur")
        command(*DOCKER, "rm", name, log="08-conteneur")
        command(*DOCKER, "ps", "-a", "--filter", f"name={name}", log="08-conteneur")
    with tempfile.TemporaryDirectory(dir=TOOLS) as tmp:
        copie = Path(tmp) / "build"
        shutil.copytree(API, copie, ignore=shutil.ignore_patterns("__pycache__", ".venv"))
        code = copie / "api" / "main.py"
        original = code.read_text(encoding="utf-8")
        essai = uuid4().hex[:8]
        code.write_text(original + f"\n# modification du code {essai}\n", encoding="utf-8")
        result["cache_bon_s"] = build("fraude-api:1.1", "09-cache-bon", copie)
        (copie / "Dockerfile.mauvais").write_text(
            "FROM python:3.12-slim\nWORKDIR /app\nCOPY . .\n"
            "RUN pip install --no-cache-dir -r requirements.txt\n"
            'CMD ["uvicorn", "api.main:app", "--host", "0.0.0.0", "--port", "8000"]\n',
            encoding="utf-8",
        )
        build("fraude-api:mauvais", "09-cache-mauvais-initial", copie, "Dockerfile.mauvais")
        code.write_text(original + f"\n# seconde modification du code {essai}\n", encoding="utf-8")
        result["cache_mauvais_s"] = build(
            "fraude-api:mauvais", "09-cache-mauvais", copie, "Dockerfile.mauvais"
        )
        command(*DOCKER, "rmi", "fraude-api:1.1", "fraude-api:mauvais", log="09-cache-mauvais")
        archive = Path(tmp) / "fraude-api-1.0.tar"
        inspect = (*DOCKER, "image", "inspect", "--format", "{{.Id}}", IMAGE)
        log = "10-portabilite"
        result["id_avant"] = command(*inspect, log=log).stdout.strip()
        command(*DOCKER, "save", "-o", str(archive), IMAGE, log=log)
        result["archive_octets"] = archive.stat().st_size
        with (LOGS / f"{log}.txt").open("a", encoding="utf-8") as stream:
            stream.write(f"Taille de l'archive : {result['archive_octets']} octets\n\n")
        command(*DOCKER, "rmi", IMAGE, log=log)
        command(*DOCKER, "load", "-i", str(archive), log=log)
        result["id_apres"] = command(*inspect, log=log).stdout.strip()
        assert result["id_avant"] == result["id_apres"]
    save("mesures-docker", result)


def load_image(tag, log):
    command(*KIND, "load", "docker-image", tag, "--name", CLUSTER, log=log)


def k(*args, **kwargs):
    return command(*KUBE, *args, **kwargs)


def rollout(log, timeout="120s", check=True):
    return k("rollout", "status", "deployment/fraude-api", f"--timeout={timeout}",
             log=log, check=check)


def pods():
    result = k("get", "pods", "-l", LABEL, "-o", "json")
    return json.loads(result.stdout)["items"]


def names(items):
    return sorted(item["metadata"]["name"] for item in items)


def show_pods(log):
    k("get", "pods", "-l", LABEL, log=log)


def client_summary(log):
    for line in (LOGS / f"{log}.txt").read_text(encoding="utf-8").splitlines():
        if line.startswith("total : "):
            return json.loads(line.removeprefix("total : "))
    raise RuntimeError(f"Bilan absent dans {log}")


@contextmanager
def client(log, duration):
    nom = "client-tp9"
    args = [*KUBE, "run", nom, "--rm", "-i", "--restart=Never", f"--image={IMAGE}",
            "--", "python", "api/client.py", str(duration)]
    with (LOGS / f"{log}.txt").open("w", encoding="utf-8") as stream:
        stream.write(f"$ kubectl run {nom} --rm -i --restart=Never --image={IMAGE} "
                     f"-- python api/client.py {duration}\n")
        stream.flush()
        process = subprocess.Popen(args, stdin=subprocess.DEVNULL, stdout=stream,
                                   stderr=subprocess.STDOUT, cwd=API, env=ENV)
        try:
            fin = time.monotonic() + 45
            while not any("erreurs:" in line for line in
                          (LOGS / f"{log}.txt").read_text(encoding="utf-8").splitlines()):
                if process.poll() is not None or time.monotonic() >= fin:
                    raise RuntimeError(f"Client Kubernetes indisponible, voir {log}.txt")
                time.sleep(0.25)
            yield
            if process.wait(timeout=duration + 30) != 0:
                raise RuntimeError(f"Échec du client Kubernetes, voir {log}.txt")
        finally:
            if process.poll() is None:
                process.terminate()
                process.wait(timeout=10)
                k("delete", "pod", nom, "--ignore-not-found", check=False)


def versions():
    with tempfile.TemporaryDirectory(dir=TOOLS) as tmp:
        copie = Path(tmp) / "build"
        shutil.copytree(API, copie, ignore=shutil.ignore_patterns("__pycache__", ".venv"))
        code = copie / "api" / "main.py"
        v2 = code.read_text(encoding="utf-8").replace('VERSION = "1.0"', 'VERSION = "2.0"')
        code.write_text(v2, encoding="utf-8")
        build("fraude-api:2.0", "18-build-v2", copie)
        load_image("fraude-api:2.0", "18-build-v2")
        code.write_text(v2.replace('VERSION = "2.0"', 'VERSION = "2.1"')
                        .replace('"model.pkl"', '"modele.pkl"'), encoding="utf-8")
        build("fraude-api:2.1", "19-build-v21", copie)
        load_image("fraude-api:2.1", "19-build-v21")


def kubernetes():
    reset_logs("13-deploiement", "14-tunnel", "16-scale", "17-avant", "17-apres",
               "18-build-v2", "18-rollout", "19-build-v21", "19-rollback")
    load_image(IMAGE, "11-cluster")
    k("apply", "-f", "k8s", log="13-deploiement")
    show_pods("13-deploiement")
    rollout("13-deploiement")
    k("get", "deployments,services,pods", log="13-deploiement")
    initial = names(pods())
    assert len(initial) == 2
    k("describe", "pod", initial[0], log="13-deploiement")
    k("logs", initial[0], log="13-deploiement")

    with (LOGS / "14-tunnel.txt").open("w", encoding="utf-8") as stream:
        with subprocess.Popen([*KUBE, "port-forward", "service/fraude-api", "8080:80"],
                              cwd=API, env=ENV, stdout=stream, stderr=subprocess.STDOUT) as tunnel:
            try:
                result = test_api(8080, "14-prediction-kubernetes")
            finally:
                tunnel.terminate()
    with client("15-client-2-pods", 10):
        pass
    result["client_2_pods"] = client_summary("15-client-2-pods")
    k("scale", "deployment/fraude-api", "--replicas=4", log="16-scale")
    show_pods("16-scale")
    rollout("16-scale")
    show_pods("16-scale")
    with client("16-client-4-pods", 6):
        pass
    result["client_4_pods"] = client_summary("16-client-4-pods")

    avant = names(pods())
    show_pods("17-avant")
    k("delete", "pod", avant[0], "--wait=false", log="17-apres")
    show_pods("17-apres")
    k("wait", "--for=delete", f"pod/{avant[0]}", "--timeout=60s", log="17-apres")
    rollout("17-apres")
    show_pods("17-apres")
    apres = names(pods())
    nouveaux = sorted(set(apres) - set(avant))
    assert len(avant) == len(apres) == 4 and len(nouveaux) == 1
    result.update(pods_avant=avant, pods_apres=apres, pod_supprime=avant[0],
                  pod_remplacant=nouveaux[0])
    k("scale", "deployment/fraude-api", "--replicas=2", log="17-apres")
    rollout("17-apres")
    save("mesures-kubernetes", result)

    versions()
    with client("18-client", 40):
        k("set", "image", "deployment/fraude-api", "api=fraude-api:2.0", log="18-rollout")
        rollout("18-rollout")
        k("rollout", "history", "deployment/fraude-api", log="18-rollout")
    result["rollout"] = client_summary("18-client")
    save("mesures-kubernetes", result)

    log = "19-rollback"
    with client("19-client", 50):
        k("set", "image", "deployment/fraude-api", "api=fraude-api:2.1", log=log)
        try:
            echec = rollout(log, "40s", check=False)
            assert echec.returncode != 0 and "timed out" in echec.stdout
            show_pods(log)
            panne = next(pod for pod in pods()
                         if pod["spec"]["containers"][0]["image"] == "fraude-api:2.1")
            erreur = k("logs", panne["metadata"]["name"], "--tail=8", log=log)
            assert "FileNotFoundError" in erreur.stdout and "modele.pkl" in erreur.stdout
        finally:
            k("rollout", "undo", "deployment/fraude-api", log=log)
            rollout(log)
        show_pods(log)
        k("rollout", "history", "deployment/fraude-api", log=log)
    result["rollback"] = client_summary("19-client")
    result["image_apres_rollback"] = k(
        "get", "deployment/fraude-api", "-o", "jsonpath={.spec.template.spec.containers[0].image}",
        log=log,
    ).stdout.strip()
    assert result["image_apres_rollback"] == "fraude-api:2.0"
    save("mesures-kubernetes", result)


def comparaison_prestop():
    log = "18-comparaison-sans-prestop"
    reset_logs(log)
    container = "/spec/template/spec/containers/0"
    patch = [
        {"op": "remove", "path": f"{container}/lifecycle"},
        {"op": "replace", "path": f"{container}/image", "value": IMAGE},
    ]
    k("patch", "deployment/fraude-api", "--type=json", "-p", json.dumps(patch), log=log)
    rollout(log)
    with client("18-client-sans-prestop", 40):
        k("set", "image", "deployment/fraude-api", "api=fraude-api:2.0", log=log)
        rollout(log)
    save("mesure-sans-prestop", client_summary("18-client-sans-prestop"))


def main():
    sys.stdout.reconfigure(encoding="utf-8", errors="replace")
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("etape", choices=("local", "premiers-conteneurs", "docker",
                                         "cluster", "kubernetes", "comparaison", "nettoyer"))
    choix = parser.parse_args().etape
    LOGS.mkdir(exist_ok=True)
    TOOLS.mkdir(exist_ok=True)
    if choix == "local":
        import joblib
        import pandas as pd
        import sklearn

        modele = joblib.load(API / "models" / "model.pkl")
        p = float(modele.predict_proba(pd.DataFrame([BENALI]))[0, 1])
        assert round(p, 4) == 0.8899
        data = {"python": ".".join(map(str, sys.version_info[:3])),
                "scikit_learn": sklearn.__version__, "probabilite_brute": p,
                "probabilite": round(p, 4)}
        save("mesure-locale", data)
        print(json.dumps(data, indent=2))
    elif choix == "premiers-conteneurs":
        premiers_conteneurs()
    elif choix == "docker":
        docker()
    elif choix == "cluster":
        reset_logs("11-cluster")
        command(*KIND, "create", "cluster", "--name", CLUSTER, "--kubeconfig",
                str(TOOLS / "kubeconfig"), "--wait", "120s", log="11-cluster")
        k("get", "nodes", log="11-cluster")
    elif choix == "kubernetes":
        kubernetes()
    elif choix == "comparaison":
        comparaison_prestop()
    else:
        reset_logs("20-nettoyage")
        k("delete", "-f", "k8s", "--ignore-not-found", log="20-nettoyage")
        command(*KIND, "delete", "cluster", "--name", CLUSTER, "--kubeconfig",
                str(TOOLS / "kubeconfig"), log="20-nettoyage")
        command(*DOCKER, "rmi", "fraude-api:2.0", "fraude-api:2.1", log="20-nettoyage")
        command(*DOCKER, "image", "ls", IMAGE, log="20-nettoyage")


if __name__ == "__main__":
    main()

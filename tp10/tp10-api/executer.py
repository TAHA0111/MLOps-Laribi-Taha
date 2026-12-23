"""Rejoue les mesures et les attaques du TP10 et conserve leurs sorties."""

import argparse
import io
import json
import os
import re
import socket
import subprocess
import sys
import time
from contextlib import contextmanager, redirect_stdout
from pathlib import Path

import requests

from appel import BENALI, afficher, requete
from attaques.essais import dictionnaire, entrees_piegees, inonder, provoquer_erreur
from preparer import preparer
from tests.charge import mesurer

RACINE = Path(__file__).resolve().parent
LOGS = RACINE / "logs"
PY = sys.executable
ENV = dict(os.environ, PYTHONIOENCODING="utf-8", PYTHONUNBUFFERED="1")
ENV.pop("API_KEY", None)
ENV.pop("LIMITE_PAR_MINUTE", None)
ENV.pop("BROUILLON_DEBUG", None)
ENV.pop("TP10_RECHARGER", None)


def enregistrer(nom, texte):
    (LOGS / nom).write_text(texte, encoding="utf-8")


def resultat(nom, donnees):
    enregistrer(nom + ".json", json.dumps(donnees, indent=2, ensure_ascii=False) + "\n")


def commande(*args, code=0, env=None):
    proc = subprocess.run(args, cwd=RACINE, env=env or ENV, capture_output=True,
                          encoding="utf-8", errors="replace")
    if code is not None and proc.returncode != code:
        raise RuntimeError(f"{subprocess.list2cmdline(args)} : code {proc.returncode}\n"
                           f"{proc.stdout}{proc.stderr}")
    return proc


def attendre(url, chemin="/health"):
    fin = time.monotonic() + 75
    while time.monotonic() < fin:
        try:
            if requete("GET", url + chemin).status_code == 200:
                return
        except requests.RequestException:
            pass
        time.sleep(0.3)
    raise RuntimeError(f"Demarrage impossible : {url}{chemin}")


def assurer_port_libre(port):
    fin = time.monotonic() + 12
    while time.monotonic() < fin:
        with socket.socket() as test:
            test.settimeout(0.25)
            if test.connect_ex(("127.0.0.1", port)) != 0:
                return
        time.sleep(0.2)
    raise RuntimeError(f"Le port local {port} est deja occupe.")


@contextmanager
def processus(nom, port, *args, pret=None, env=None):
    assurer_port_libre(port)
    with (LOGS / (nom + ".txt")).open("w", encoding="utf-8") as trace:
        trace.write("$ python " + subprocess.list2cmdline(args) + "\n")
        trace.flush()
        proc = subprocess.Popen([PY, *args], cwd=RACINE, env=ENV | (env or {}),
                                stdout=trace, stderr=subprocess.STDOUT,
                                creationflags=getattr(subprocess, "CREATE_NEW_PROCESS_GROUP", 0))
        try:
            if pret:
                attendre(*pret)
            yield
        finally:
            if proc.poll() is None:
                if os.name == "nt":
                    commande("taskkill", "/PID", str(proc.pid), "/T", "/F", code=None)
                else:
                    proc.terminate()
                proc.wait(timeout=15)


def uvicorn(module, port, nom, *options, tls=False, chemin="/health", env=None):
    url = f"{'https' if tls else 'http'}://127.0.0.1:{port}"
    return processus(nom, port, "-m", "uvicorn", module + ":app",
                     "--host", "127.0.0.1", "--port", str(port), *options,
                     pret=(url, chemin), env=env)


def afficher_appel(methode, url, corps=None, cle=None):
    etiquette = f" {json.dumps(corps, ensure_ascii=False)}" if corps is not None else ""
    print(f"$ {methode} {url}{etiquette}")
    rep = requete(methode, url, corps, cle)
    afficher(rep)
    return rep


@contextmanager
def transcription(nom):
    sortie = io.StringIO()
    try:
        with redirect_stdout(sortie):
            yield
    finally:
        enregistrer(nom + ".txt", sortie.getvalue())


def benali(reponse):
    assert reponse.status_code == 200
    assert reponse.json()["probabilite"] == 0.8899 and reponse.json()["fraude"] is True


def parties_ab():
    flask = "http://127.0.0.1:5000"
    base = "http://127.0.0.1:8100"
    lent = "http://127.0.0.1:8001"
    with processus("02-serveur-flask", 5000, "-m", "flask", "--app", "flask_app", "run",
                   "--host", "127.0.0.1", "--port", "5000", pret=(flask, "/health")):
        with uvicorn("fastapi_app", 8100, "02-serveur-fastapi"):
            with transcription("02-flask-fastapi"):
                for nom, url, code in (("Flask", flask, 500), ("FastAPI", base, 422)):
                    print(nom)
                    benali(afficher_appel("POST", url + "/predict", BENALI))
                    assert afficher_appel("POST", url + "/predict",
                                          dict(BENALI, montant="abc")).status_code == code
                    print()
    print("Flask 500 et FastAPI 422 verifies.", flush=True)
    mesures = {}
    with uvicorn("api.main", 8100, "04-serveur"):
        with transcription("04-http"):
            curl = commande("curl.exe" if os.name == "nt" else "curl", "-sv", base + "/health")
            print("$ curl -sv " + base + "/health\n" + curl.stderr + curl.stdout)
            assert afficher_appel("GET", base + "/health").json()["modele_charge"]
            assert afficher_appel("GET", base + "/v1/model-info").json()["variables"] == list(BENALI)
            benali(afficher_appel("POST", base + "/v1/predict", BENALI))
            for methode, route, corps, code in (
                ("POST", "/v1/predict", dict(BENALI, montant=-5), 422),
                ("POST", "/v1/predict", dict(BENALI, pays="MA"), 422),
                ("GET", "/v1/predict", None, 405),
                ("POST", "/predict", BENALI, 404),
                ("POST", "/v1/predict", dict(BENALI, montant=0), 422),
            ):
                assert afficher_appel(methode, base + route, corps).status_code == code
            swagger = requete("GET", base + "/docs")
            assert swagger.ok and "SwaggerUIBundle" in swagger.text
            spec = requete("GET", base + "/openapi.json").json()
            print("Swagger /docs : 200 ; routes OpenAPI :", ", ".join(spec["paths"]))
        for nom, option in (("05-tests", "0"), ("06-tests-lent", "1")):
            test = commande(PY, "-m", "pytest", "-q", env=ENV | {"TP10_RECHARGER": option})
            enregistrer(nom + ".txt", "$ python -m pytest -q\n" + test.stdout + test.stderr)
        print("Les 5 tests passent avec chaque variante. Mesures en cours.", flush=True)
        mesures["charge_unique"] = mesurer(base + "/v1/predict", 200, 1)
        with uvicorn("api.main_lent", 8001, "06-serveur-lent"):
            mesures["recharge"] = mesurer(lent + "/v1/predict", 200, 1)
        mesures["un_worker"] = mesurer(base + "/v1/predict", 400, 20)
        resultat("mesures", mesures)
    with uvicorn("api.main", 8100, "07-serveur-2-workers", "--workers", "2"):
        fin = time.monotonic() + 60
        journal = LOGS / "07-serveur-2-workers.txt"
        while journal.read_text(encoding="utf-8").count("Application startup complete") < 2:
            if time.monotonic() > fin:
                raise RuntimeError("Le second worker n'a pas demarre.")
            time.sleep(0.2)
        mesures["deux_workers"] = mesurer(base + "/v1/predict", 400, 20)
    resultat("mesures", mesures)
    print(json.dumps(mesures, indent=2), flush=True)


def partie_c():
    cle = preparer()
    assert len(cle) == 43
    mauvais = "http://127.0.0.1:8001/v1/predict"
    bon = "https://127.0.0.1:8443/v1/predict"
    tls = ("--env-file", ".env", "--ssl-certfile", "certs/server.pem",
           "--ssl-keyfile", "certs/server.key")
    resultats = {}
    with uvicorn("api.brouillon", 8001, "08-journal-brouillon", chemin="/openapi.json"):
        with uvicorn("api.main_securisee", 8443, "08-journal-securisee", *tls, tls=True):
            with transcription("08-verifications"):
                afficher_appel("GET", "https://127.0.0.1:8443/health")
                for url, secret in ((mauvais, "admin"), (bon, cle)):
                    benali(afficher_appel("POST", url, BENALI, secret))
                assert afficher_appel("POST", bon, BENALI).status_code == 401
                assert afficher_appel("GET", "https://127.0.0.1:8443/v1/model-info",
                                      cle=cle).status_code == 200
            with transcription("09-clients"):
                for port, cible, protocole, secret in ((9001, 8001, "http", "admin"),
                                                       (9443, 8443, "https", cle)):
                    nom = f"09-espion-{protocole}"
                    with processus(nom, port, "attaques/espion.py", str(port), str(cible)):
                        base = f"{protocole}://127.0.0.1:{port}"
                        attendre(base, "/openapi.json")
                        benali(afficher_appel("POST", base + "/v1/predict", BENALI, secret))
            clair = (LOGS / "09-espion-http.txt").read_text(encoding="utf-8")
            chiffre = (LOGS / "09-espion-https.txt").read_text(encoding="utf-8")
            assert "X-API-Key: admin" in clair and '"montant": 1800' in clair
            assert "17 03 03" in chiffre and "X-API-Key" not in chiffre and cle not in chiffre
            with transcription("10-dictionnaire"):
                print("Brouillon HTTP")
                assert dictionnaire(mauvais) == [401] * 10 + [200]
                print("\nVersion securisee HTTPS")
                assert dictionnaire(bon) == [401] * 14
            with transcription("12-validation"):
                print("Brouillon HTTP")
                resultats["validation_brouillon"] = entrees_piegees(mauvais, "admin")
                print("\nVersion securisee HTTPS")
                resultats["validation_securisee"] = entrees_piegees(bon, cle)
                assert resultats["validation_brouillon"] == [200, 200, 500, 200, 500, 500]
                assert resultats["validation_securisee"] == [422] * 6
            with transcription("14-erreurs"):
                print("Brouillon (debug actif)")
                resultats["erreur_debug"] = provoquer_erreur(mauvais, "admin")
                print("\nVersion securisee")
                resultats["erreur_securisee"] = provoquer_erreur(bon, cle)
                assert resultats["erreur_debug"]["trace"]
                assert resultats["erreur_securisee"]["code"] == 422
        # Redemarrage pour mesurer une fenetre de quota vide.
        with uvicorn("api.main_securisee", 8443, "13-journal-quota", *tls, tls=True):
            with transcription("13-inondation"):
                print("Brouillon HTTP")
                resultats["inondation_brouillon"] = inonder(mauvais, "admin", 100)
                print("\nVersion securisee HTTPS")
                resultats["inondation_securisee"] = inonder(bon, cle, 100)
                assert resultats["inondation_brouillon"] == {200: 100}
                assert resultats["inondation_securisee"] == {200: 60, 429: 40}
                refus = afficher_appel("POST", bon, BENALI, cle)
                print("Retry-After :", refus.headers["Retry-After"])
                assert refus.status_code == 429
    with uvicorn("api.brouillon", 8001, "14-serveur-sans-debug", chemin="/openapi.json",
                 env={"BROUILLON_DEBUG": "0"}):
        with redirect_stdout(io.StringIO()) as suite:
            print("\nBrouillon (debug desactive)")
            resultats["erreur_sans_debug"] = provoquer_erreur(mauvais, "admin")
        with (LOGS / "14-erreurs.txt").open("a", encoding="utf-8") as journal:
            journal.write(suite.getvalue())
        assert resultats["erreur_sans_debug"] == {"code": 500, "longueur": 21, "trace": False}
    logs = [(LOGS / (nom + ".txt")).read_text(encoding="utf-8") for nom in
            ("08-journal-brouillon", "08-journal-securisee", "13-journal-quota")]
    assert "cle=admin donnees=" in logs[0]
    assert all(cle not in log and "donnees=" not in log for log in logs[1:])
    with transcription("16-journal"):
        print("Brouillon HTTP")
        print(next(ligne for ligne in logs[0].splitlines() if "cle=admin donnees=" in ligne))
        print("\nVersion securisee HTTPS")
        print(next(ligne for ligne in logs[1].splitlines() if "prediction id=" in ligne))
        for code, log in (("401", logs[1]), ("422", logs[1]), ("429", logs[2])):
            print(next(ligne for ligne in log.splitlines() if f'" {code} ' in ligne))
    resultat("securite-http", resultats)
    print("HTTPS, dictionnaire, validation, debit, erreurs et journaux verifies.", flush=True)


def docker(*args, code=0, filtre=None):
    proc = commande("docker", *args, code=code)
    print("$ docker " + subprocess.list2cmdline(args))
    sortie = (proc.stdout + proc.stderr).strip()
    if filtre:
        sortie = "\n".join(ligne for ligne in sortie.splitlines() if filtre in ligne)
    print(sortie or "(aucune sortie)")
    return sortie


def partie_docker(construire):
    cle = preparer()
    mauvais, bon = "fraude-api:mauvais", "fraude-api:securisee"
    if construire:
        with transcription("11-build"):
            docker("build", "--progress", "plain", "-f", "Dockerfile.mauvais", "-t", mauvais, ".")
            docker("build", "--progress", "plain", "-t", bon, ".")
    with transcription("11-secrets"):
        for fichier in ("api/brouillon.py", "api/main_securisee.py"):
            contenu = (RACINE / fichier).read_text(encoding="utf-8")
            print(fichier + " : " + re.search(r"^CLE_API = .+$", contenu, re.M)[0])
        assert "API_KEY=k3y-ex3mple-2026" in docker("history", "--no-trunc", mauvais, filtre="API_KEY")
        assert docker("run", "--rm", mauvais, "printenv", "API_KEY") == "k3y-ex3mple-2026"
        assert not docker("history", "--no-trunc", bon, filtre="API_KEY")
        assert not docker("run", "--rm", bon, "printenv", "API_KEY", code=1)
        docker("run", "--rm", bon, "sh", "-c",
               "test ! -e .env && test ! -e certs && test ! -e api/brouillon.py")
        print("Absence de .env, certs et brouillon confirmee dans le systeme de fichiers.")
    actifs = []
    try:
        with transcription("15-conteneurs"):
            for nom, image, port, options, secret in (
                ("tp10-mauvais", mauvais, 8081, (), "k3y-ex3mple-2026"),
                ("tp10-securisee", bon, 8082, ("--env-file", ".env"), cle),
            ):
                assurer_port_libre(port)
                print()
                identifiant = docker("run", "-d", "--name", nom, "-p", f"127.0.0.1:{port}:8000",
                                    *options, image).splitlines()[-1]
                actifs.append(identifiant)
                base = f"http://127.0.0.1:{port}"
                attendre(base)
                benali(afficher_appel("POST", base + "/v1/predict", BENALI, secret))
                durci = nom == "tp10-securisee"
                assert docker("exec", nom, "whoami") == ("app" if durci else "root")
                touche = docker("exec", nom, "touch", "models/modele_pirate.pkl",
                                code=1 if durci else 0)
                assert ("Permission denied" in touche) == durci
                fichiers = docker("exec", nom, "ls", "-l", "models")
                assert ("modele_pirate.pkl" in fichiers) != durci
    finally:
        with transcription("17-nettoyage-docker"):
            if actifs:
                docker("rm", "-f", *actifs)
    with (LOGS / "17-nettoyage-docker.txt").open("a", encoding="utf-8") as stream:
        with redirect_stdout(stream):
            docker("rmi", mauvais)
            docker("image", "inspect", bon, "--format", "{{.Id}} {{.Config.User}}")
    print("Secrets et permissions verifies. Image securisee conservee.", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("partie", choices=("ab", "securite", "docker", "tout"))
    parser.add_argument("--images-preconstruites", action="store_true")
    args = parser.parse_args()
    LOGS.mkdir(exist_ok=True)
    if args.partie in ("ab", "tout"):
        parties_ab()
    if args.partie in ("securite", "tout"):
        partie_c()
    if args.partie in ("docker", "tout"):
        partie_docker(not args.images_preconstruites)

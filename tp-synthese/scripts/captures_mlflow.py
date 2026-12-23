"""
Pilotage de Chrome (DevTools Protocol) pour produire les captures d'ecran de
l'interface MLflow.

Chrome headless est lance avec --remote-debugging-port, puis la page est
pilotee par CDP : navigation, bascule vers l'onglet "Model training" (interface
classique des runs MLflow), fermeture des panneaux, puis capture d'ecran.

Chaque capture est filigranee avec le nom du poste et l'URL (exigence du
cahier des charges : le nom de la machine doit rester visible sur au moins
une capture par phase).

Usage :  python scripts/captures_mlflow.py
"""

import base64
import json
import os
import shutil
import socket
import subprocess
import time

import requests
import websocket
from PIL import Image, ImageDraw, ImageFont

PROJ = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
DOSSIER = os.path.join(PROJ, "screenshots")
CHROME = r"C:\Program Files\Google\Chrome\Application\chrome.exe"
PORT = 9222
MLFLOW = "http://127.0.0.1:5000"
POSTE = os.environ.get("COMPUTERNAME", "POSTE")


def port_ouvert(port):
    with socket.socket(socket.AF_INET, socket.SOCK_STREAM) as s:
        s.settimeout(1)
        return s.connect_ex(("127.0.0.1", port)) == 0


def lancer_chrome():
    if port_ouvert(PORT):
        return None
    profil = os.path.join(os.environ["TEMP"], "chrome_mlflow_captures")
    shutil.rmtree(profil, ignore_errors=True)
    proc = subprocess.Popen([
        CHROME, "--headless=new", "--disable-gpu", "--no-sandbox",
        "--hide-scrollbars", "--window-size=1760,1150",
        "--remote-debugging-port", str(PORT), "--remote-allow-origins=*",
        "--user-data-dir", profil, "--no-first-run", "--no-default-browser-check",
        "--disable-features=Translate,MediaRouter", "about:blank",
    ], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(60):
        if port_ouvert(PORT):
            return proc
        time.sleep(0.5)
    raise RuntimeError("Chrome n'a pas demarre")


class CDP:
    """Client CDP minimal, avec reconnexion automatique."""

    def __init__(self):
        self.ws = None
        self.id = 0
        self.connecter()

    def connecter(self):
        cible = None
        for _ in range(40):
            try:
                for t in requests.get(f"http://127.0.0.1:{PORT}/json").json():
                    if t.get("type") == "page":
                        cible = t
                        break
                if cible:
                    break
            except Exception:
                pass
            time.sleep(0.5)
        if not cible:
            raise RuntimeError("aucune page Chrome trouvee")
        self.ws = websocket.create_connection(cible["webSocketDebuggerUrl"],
                                              timeout=60, suppress_origin=True)
        self.id = 0
        for m in ("Page.enable", "Runtime.enable"):
            self.envoyer(m)

    def envoyer(self, methode, **params):
        self.id += 1
        for tentative in range(3):
            try:
                self.ws.send(json.dumps({"id": self.id, "method": methode,
                                         "params": params}))
                while True:
                    reponse = json.loads(self.ws.recv())
                    if reponse.get("id") == self.id:
                        if "error" in reponse:
                            raise RuntimeError(f"{methode} : {reponse['error']}")
                        return reponse.get("result", {})
            except Exception:
                if tentative == 2:
                    raise
                self.connecter()

    def evaluer(self, expression):
        try:
            res = self.envoyer("Runtime.evaluate", expression=expression,
                                returnByValue=True)
            return res.get("result", {}).get("value")
        except Exception:
            return None

    def capturer(self, chemin):
        data = self.envoyer("Page.captureScreenshot", format="png",
                            captureBeyondViewport=True)["data"]
        with open(chemin, "wb") as f:
            f.write(base64.b64decode(data))


JS_FERMER = """
(function() {
  const boutons = Array.from(document.querySelectorAll('button'));
  for (const b of boutons) {
    const t = (b.getAttribute('aria-label') || b.textContent || '').trim();
    if (t === 'Close' || t === '\\u00d7' || t === 'Got it') { try { b.click(); } catch(e) {} }
  }
  return true;
})()
"""

JS_CLIC = """
(function(texte) {
  let meilleur = null, aire = 1e12;
  const tous = Array.from(document.querySelectorAll('*'));
  for (const el of tous) {
    const t = (el.textContent || '').trim();
    if (t !== texte) continue;
    const r = el.getBoundingClientRect();
    if (r.width <= 0 || r.height <= 0) continue;
    const a = r.width * r.height;
    if (a < aire) { aire = a; meilleur = {x: r.left + r.width/2, y: r.top + r.height/2}; }
  }
  return meilleur ? JSON.stringify(meilleur) : null;
})(%s)
"""


def cliquer(cdp, texte):
    """Clic reel (evenements souris) sur l'element dont le texte est exact."""
    for _ in range(8):
        position = cdp.evaluer(JS_CLIC % json.dumps(texte))
        if position:
            try:
                p = json.loads(position)
            except Exception:
                return False
            for typ in ("mouseMoved", "mousePressed", "mouseReleased"):
                cdp.envoyer("Input.dispatchMouseEvent", type=typ,
                            x=p["x"], y=p["y"], button="left", clickCount=1)
            time.sleep(2.5)
            return True
        time.sleep(1.0)
    return False


def colonnes_metriques(cdp, metriques):
    """Ouvre le menu 'Columns' et coche les colonnes de metriques demandees."""
    if not cliquer(cdp, "Columns"):
        return False
    time.sleep(1.5)
    for m in metriques:
        cliquer(cdp, m)
    time.sleep(1.0)
    # on ferme le panneau (clic dehors)
    cdp.envoyer("Input.dispatchMouseEvent", type="mousePressed", x=700, y=600,
                button="left", clickCount=1)
    cdp.envoyer("Input.dispatchMouseEvent", type="mouseReleased", x=700, y=600,
                button="left", clickCount=1)
    time.sleep(1.5)
    return True


def aller(cdp, url, delai=4.0):
    # Un changement de hash seul ne recharge pas la page : on force un
    # rechargement complet, sinon le routeur de l'application MLflow
    # reste dans un etat incoherent ("Something went wrong").
    cdp.envoyer("Page.navigate", url=url)
    time.sleep(1.5)
    cdp.envoyer("Page.reload", ignoreCache=True)
    for _ in range(50):
        if cdp.evaluer("document.readyState") == "complete":
            break
        time.sleep(0.4)
    time.sleep(delai)
    cdp.evaluer(JS_FERMER)
    time.sleep(0.8)


def filigrane(chemin, legende):
    img = Image.open(chemin).convert("RGB")
    bandeau = 34
    fond = Image.new("RGB", (img.width, img.height + bandeau), (16, 20, 26))
    fond.paste(img, (0, bandeau))
    d = ImageDraw.Draw(fond)
    try:
        police = ImageFont.truetype("consola.ttf", 15)
    except Exception:
        police = ImageFont.load_default()
    d.text((10, 8), legende, fill=(120, 220, 150), font=police)
    fond.save(chemin)


def capturer(cdp, nom, url, legende, delai=4.0):
    aller(cdp, url, delai=delai)
    chemin = os.path.join(DOSSIER, nom)
    cdp.capturer(chemin)
    filigrane(chemin, legende)
    print(f"  capture : {nom}")
    return chemin


def run_ids():
    reponse = requests.post(f"{MLFLOW}/api/2.0/mlflow/runs/search",
                            json={"experiment_ids": ["2"], "max_results": 100})
    accepte = refuse = None
    for run in reponse.json().get("runs", []):
        tags = {t["key"]: t["value"] for t in run["data"].get("tags", [])}
        if tags.get("statut") == "accepte" and accepte is None:
            accepte = run["info"]["run_id"]
        if tags.get("statut") == "refuse" and refuse is None:
            refuse = run["info"]["run_id"]
    return accepte, refuse


def main():
    os.makedirs(DOSSIER, exist_ok=True)
    accepte, refuse = run_ids()
    print(f"run accepte : {accepte}\nrun refuse  : {refuse}")
    proc = lancer_chrome()
    try:
        cdp = CDP()
        horodatage = time.strftime("%d/%m/%Y %H:%M")

        # --- bascule definitive vers l'interface classique "Model training" --
        aller(cdp, f"{MLFLOW}/#/experiments/1", delai=5.0)
        print("  bascule vers 'Model training' :", cliquer(cdp, "Model training"))
        time.sleep(3.0)
        print("  URL courante :", cdp.evaluer("location.href"))

        print("Captures de l'interface MLflow :")

        # --- Phase B : tableau des runs + colonnes de metriques ------------
        aller(cdp, f"{MLFLOW}/#/experiments/1/runs", delai=6.0)
        colonnes_metriques(cdp, ["f1", "precision", "recall", "duree_entrainement_s"])
        chemin = os.path.join(DOSSIER, "mlflow_01_exploration_runs.png")
        cdp.capturer(chemin)
        filigrane(chemin, f"{POSTE}  |  {MLFLOW}/#/experiments/1/runs  |  {horodatage}"
                           f"  |  Phase B - tableau des 7 runs avec les metriques")
        print("  capture : mlflow_01_exploration_runs.png")

        # --- Phase C : tableau des runs du pipeline -------------------------
        aller(cdp, f"{MLFLOW}/#/experiments/2/runs", delai=6.0)
        colonnes_metriques(cdp, ["f1", "precision", "recall"])
        chemin = os.path.join(DOSSIER, "mlflow_03_pipeline_runs.png")
        cdp.capturer(chemin)
        filigrane(chemin, f"{POSTE}  |  {MLFLOW}/#/experiments/2/runs  |  {horodatage}"
                           f"  |  Phase C - runs du pipeline (parent + 3 enfants + refus)")
        print("  capture : mlflow_03_pipeline_runs.png")

        # --- Phase C : run parent accepte -----------------------------------
        capturer(cdp, "mlflow_04_run_parent_accepte.png",
                 f"{MLFLOW}/#/experiments/2/runs/{accepte}",
                 f"{POSTE}  |  run parent accepte (parametres, metriques, tags)  |  {horodatage}",
                 delai=6.0)

        # --- Phase C : run refuse -------------------------------------------
        capturer(cdp, "mlflow_05_run_refuse.png",
                 f"{MLFLOW}/#/experiments/2/runs/{refuse}",
                 f"{POSTE}  |  run REFUSE : statut=refuse, F1 < seuil  |  {horodatage}",
                 delai=6.0)

        # --- Phase C : artefacts (matrice de confusion) ----------------------
        aller(cdp, f"{MLFLOW}/#/experiments/2/runs/{accepte}", delai=6.0)
        cliquer(cdp, "Artifacts")
        time.sleep(2.5)
        chemin = os.path.join(DOSSIER, "mlflow_06_artefacts_matrice.png")
        cdp.capturer(chemin)
        filigrane(chemin, f"{POSTE}  |  artefacts du run : matrice de confusion  |  {horodatage}")
        print("  capture : mlflow_06_artefacts_matrice.png")

        # --- Phase D : le registre et les alias ----------------------------
        capturer(cdp, "mlflow_07_registre_alias.png",
                 f"{MLFLOW}/#/models",
                 f"{POSTE}  |  {MLFLOW}/#/models  |  {horodatage}  |  "
                 f"Registre medicament-generique : alias production / staging",
                 delai=7.0)

        print("Termine.")
    finally:
        if proc:
            proc.terminate()


if __name__ == "__main__":
    main()

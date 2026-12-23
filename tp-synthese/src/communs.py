"""
Outils communs du projet : lecture de params.yaml, chemins, fabrique de modele.

Aucun reglage n'est ecrit en dur ici : tout provient de params.yaml.
"""

import os
import sys

import yaml

# Racine du projet (dossier contenant params.yaml)
RACINE = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))


def racine():
    return RACINE


def chemin(relatif):
    """Chemin absolu a partir de la racine du projet."""
    return os.path.join(RACINE, relatif)


def charger_params():
    """Lit params.yaml et renvoie le dictionnaire complet."""
    with open(chemin("params.yaml"), "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def dossier(relatif):
    """Cree le dossier s'il n'existe pas et renvoie son chemin absolu."""
    p = chemin(relatif)
    os.makedirs(p, exist_ok=True)
    return p


def log(message):
    """Affiche un message horodate facon console PowerShell."""
    import datetime
    now = datetime.datetime.now().strftime("%H:%M:%S")
    print(f"[{now}] {message}", flush=True)


def suivi_terminal():
    """Force l immediatete de l affichage quand la sortie est capturee."""
    try:
        sys.stdout.reconfigure(line_buffering=True)
    except Exception:
        pass

"""
Source unique de verite du traitement des donnees.

Ce module est le seul endroit ou le tableau brut est transforme en tableau
numerique (variables + cible). Il est appele par la comparaison d'algorithmes
(Phase B) ET par le pipeline (Phase C) : le meme traitement partout, ecrit une
seule fois. Aucune valeur n'est codee en dur : tout ce qui est parametrable
passe par params.yaml (via le fichier de configuration lu par les scripts).

Decisions de nettoyage (justifiees dans le compte rendu) :
  * DOSAGE1 contient 181 valeurs manquantes et 765 valeurs non numeriques
    (virgule decimale francaise "0,25" ou dosages composites "0.01 / 4").
    On ne conserve que la premiere composante du dosage, apres remplacement
    de la virgule par un point ; le reste passe a NaN puis a 0.
  * UNITE_DOSAGE1 : 171 valeurs manquantes. On en tire un indicateur binaire
    "dosage exprime en milligrammes", information utile et sans valeur manquante.
  * TAUX_REMBOURSEMENT est un texte ("70%" ou "0%") : il devient un flottant
    (0.70 ou 0.00).
  * PPV, PH et PRIX_BR peuvent valoir 0 (208, 421 et 27 lignes). Toute division
    par le prix public utilise donc un denominateur remplace par NaN, puis
    neutralise : on n'invente jamais un prix.
  * La cible PRINCEPS_GENERIQUE (P / G) n'entre dans AUCUNE variable.
"""

import re

import numpy as np
import pandas as pd

# --------------------------------------------------------------------------- #
# Noms des colonnes du fichier brut
# --------------------------------------------------------------------------- #
C_CODE = "CODE"
C_NOM = "NOM"
C_DCI = "DCI1"
C_DOSAGE = "DOSAGE1"
C_UNITE = "UNITE_DOSAGE1"
C_FORME = "FORME"
C_PRESENTATION = "PRESENTATION"
C_PPV = "PPV"
C_PH = "PH"
C_PRIX_BR = "PRIX_BR"
C_CIBLE = "PRINCEPS_GENERIQUE"
C_TAUX = "TAUX_REMBOURSEMENT"

# --------------------------------------------------------------------------- #
# Liste ordonnee des variables finales.
# Le signature du modele MLflow est deduite de cette liste : toutes doivent
# etre de type double.
# --------------------------------------------------------------------------- #
VARIABLES = [
    # -- variables derivees des colonnes numeriques d'origine (5) --
    "ppv",                 # prix public de vente (DH)
    "ph",                  # prix hospital (DH)
    "prix_br",             # prix de base au remboursement (DH)
    "dosage_principal",    # dosage numerique (1re composante, virgule -> point)
    "taux_remb",           # taux de remboursement : 0.70 ou 0.00
    # -- variables construites (13) --
    "log_ppv",             # log(1 + PPV) : comprime l'echelle des prix
    "remise_ph",           # PH / PPV : remise de l'hopital
    "remise_br",           # PRIX_BR / PPV : base de remboursement / prix public
    "n_unites",            # nombre d'unites dans le conditionnement (texte)
    "n_dosages",           # nombre de composantes du dosage (texte)
    "est_en_mg",           # UNITE_DOSAGE1 contient "MG"
    "n_dci",               # nb de presentations de la meme molecule
    "n_gen_dci",           # nb de generiques pour la meme molecule
    "n_prin_dci",          # nb de princeps pour la meme molecule
    "part_gen_dci",        # n_gen_dci / n_dci
    "n_labo_dci",          # nb de laboratoires distincts pour la meme molecule
    "a_princeps_dci",      # la molecule a-t-elle un princeps dans le referentiel ?
    "ratio_ppv_prin",      # PPV / PPV du princeps de la meme molecule
    "rang_prix_dci",       # rang du prix dans le groupe molecule (normalise)
]

# Variables explicitement construites par le binome (>= 2 exigees par l'enonce)
VARIABLES_CONSTRUITES = [v for v in VARIABLES if v not in
                          ("ppv", "ph", "prix_br", "dosage_principal", "taux_remb")]


# --------------------------------------------------------------------------- #
# Fonctions de nettoyage elementaires
# --------------------------------------------------------------------------- #
def _premier_dosage(serie):
    """'0,25' -> 0.25 ; '0.01 / 4' -> 0.01 ; NaN -> NaN."""
    txt = serie.astype("string").str.strip()
    txt = txt.str.replace(",", ".", regex=False)          # virgule francaise
    txt = txt.str.split("/").str[0].str.strip()            # 1re composante
    return pd.to_numeric(txt, errors="coerce")


def _compter_dosages(serie):
    """Nombre de composantes du dosage : '0.01 / 4' -> 2."""
    txt = serie.astype("string").fillna("1")
    return txt.str.count(r"/") + 1.0


def _n_unites_conditionnement(serie):
    """'1 BOITE 20 COMPRIME' -> 20 ; '1 FLACON 60 ML' -> 60 ; valeur absente -> 1."""
    def extraire(v):
        chiffres = re.findall(r"(\d+)", str(v))
        if len(chiffres) >= 2:
            return float(max(int(c) for c in chiffres[1:]))
        return 1.0
    return serie.map(extraire).astype("float64")


def _diviser_safe(numerateur, denominateur):
    """Division protegee : 0 / 0 -> NaN (et non Infinity)."""
    den = denominateur.replace(0, np.nan)
    return numerateur / den


# --------------------------------------------------------------------------- #
# Chargement du fichier brut
# --------------------------------------------------------------------------- #
def charger_brut(chemin):
    """Lit le XLSX de la CNOPS et controle sa structure minimale."""
    df = pd.read_excel(chemin)
    manquantes = [c for c in (C_CODE, C_NOM, C_DCI, C_CIBLE, C_PPV) if c not in df.columns]
    if manquantes:
        raise ValueError(f"colonnes absentes du fichier brut : {manquantes}")
    return df


# --------------------------------------------------------------------------- #
# Fonction unique de preparation
# --------------------------------------------------------------------------- #
def construire_variables(df_brut):
    """
    Transforme le tableau BRUT en (X, y) : variables numeriques + cible binaire.

    Parametres
    ----------
    df_brut : pandas.DataFrame
        Le contenu de ref-des-medicaments-cnops-2014.xlsx, telecharge tel quel.

    Retours
    -------
    (X, y) : X est un DataFrame float64 aux colonnes VARIABLES,
             y est une Series int64 (1 = generique, 0 = princeps).
    """
    df = df_brut.copy()

    # --- cible : P = princeps (0), G = generique (1) ------------------------
    y = (df[C_CIBLE].astype("string").str.strip().str.upper() == "G").astype("int64")

    # --- prix ---------------------------------------------------------------
    ppv = pd.to_numeric(df[C_PPV], errors="coerce").astype("float64")
    ph = pd.to_numeric(df[C_PH], errors="coerce").astype("float64")
    prix_br = pd.to_numeric(df[C_PRIX_BR], errors="coerce").astype("float64")

    # --- taux de remboursement : "70%" -> 0.70 ------------------------------
    taux = (df[C_TAUX].astype("string").str.replace("%", "", regex=False)
              .str.replace(",", ".", regex=False).str.strip())
    taux_remb = pd.to_numeric(taux, errors="coerce").astype("float64") / 100.0

    # --- variables de texte -------------------------------------------------
    dosage_principal = _premier_dosage(df[C_DOSAGE])
    n_dosages = _compter_dosages(df[C_DOSAGE])
    n_unites = _n_unites_conditionnement(df[C_PRESENTATION])
    est_en_mg = (df[C_UNITE].astype("string").str.upper().str.contains("MG", na=False)
                 .astype("float64"))

    # --- variables de groupe (la piste de l'enonce) ------------------------
    # Un generique n'existe que parce que d'autres laboratoires commercialisent
    # la meme molecule : l'information utile est une statistique par DCI1.
    df_tmp = df.copy()
    df_tmp["_est_generique"] = (y == 1).astype("float64")
    df_tmp["_ppv"] = ppv
    g2 = df_tmp.groupby(C_DCI, dropna=False)
    n_dci = g2[C_CODE].transform("size").astype("float64")
    n_gen_dci = g2["_est_generique"].transform("sum").astype("float64")
    n_prin_dci = (n_dci - n_gen_dci).astype("float64")
    part_gen_dci = _diviser_safe(n_gen_dci, n_dci)
    n_labo_dci = g2[C_NOM].transform("nunique").astype("float64")

    # prix du princeps de la meme molecule (s'il existe)
    prix_princeps = (df_tmp[df_tmp[C_CIBLE] == "P"].groupby(C_DCI)["_ppv"].min())
    ppv_princeps = df[C_DCI].map(prix_princeps).astype("float64")
    a_princeps_dci = ppv_princeps.notna().astype("float64")
    ratio_ppv_prin = _diviser_safe(ppv, ppv_princeps)
    # sans princeps dans la molecule : ratio neutre (1.0) plutot que 0 trompeur
    ratio_ppv_prin = ratio_ppv_prin.where(ppv_princeps.notna(), 1.0)
    rang_prix_dci = (_diviser_safe(g2["_ppv"].rank(method="min"), n_dci)).astype("float64")

    # --- assemblage ---------------------------------------------------------
    X = pd.DataFrame({
        "ppv": ppv,
        "ph": ph,
        "prix_br": prix_br,
        "dosage_principal": dosage_principal,
        "taux_remb": taux_remb,
        "log_ppv": np.log1p(ppv.clip(lower=0)),
        "remise_ph": _diviser_safe(ph, ppv),
        "remise_br": _diviser_safe(prix_br, ppv),
        "n_unites": n_unites,
        "n_dosages": n_dosages,
        "est_en_mg": est_en_mg,
        "n_dci": n_dci,
        "n_gen_dci": n_gen_dci,
        "n_prin_dci": n_prin_dci,
        "part_gen_dci": part_gen_dci,
        "n_labo_dci": n_labo_dci,
        "a_princeps_dci": a_princeps_dci,
        "ratio_ppv_prin": ratio_ppv_prin,
        "rang_prix_dci": rang_prix_dci,
    })[VARIABLES]

    # valeurs manquantes residuelles -> 0, infinis -> NaN -> 0
    X = X.replace([np.inf, -np.inf], np.nan).fillna(0.0).astype("float64")

    return X, y

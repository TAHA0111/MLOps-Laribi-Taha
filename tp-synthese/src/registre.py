"""
Phase D - REGISTRE, ALIAS, PROMOTION ET RETOUR ARRIERE.

Ce script fait tout le cycle de vie d'un modele promu :

  1. Retrouve les executions de pipeline ACCEPTEs (tag statut=accepte) dans
     l'experimentation `medicaments-pipeline`.
  2. Enregistre les DEUX meilleures en versions du modele `medicament-generique`
     (v1 = meilleur reglage, v2 = reglage plus simple qui passe aussi le seuil).
  3. Pose l'alias `production` sur la meilleure et `staging` sur l'autre,
     et ajoute une description a la version de production.
  4. Charge le modele PAR SON ALIAS et predit pour deux medicaments reels
     (un generique, un princeps).
  5. Simule une PROMOTION (production passe sur la candidate) puis un
     RETOUR ARRIERE (production revient a la version precedente).
     Le code de chargement ne change PAS d'une ligne : seule l'affectation
     de l'alias bouge. C'est tout l'interet de l'alias.

Usage :  python src/registre.py
"""

import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import mlflow
import pandas as pd
from mlflow import MlflowClient

from communs import charger_params, chemin, log
from variables import charger_brut, construire_variables

COLONNE_CIBLE = "generique"


def deux_exemples_reels(df, X):
    """Deux lignes reelles du fichier : un generique et un princeps."""
    cible = (df["PRINCEPS_GENERIQUE"] == "G").to_numpy()
    i_gen = int(pd.Series(cible).to_numpy().nonzero()[0][0])
    i_prin = int(pd.Series(~cible).to_numpy().nonzero()[0][0])
    lignes = []
    for i, etiquette in ((i_gen, "generique"), (i_prin, "princeps")):
        lignes.append({
            "code": df.iloc[i]["CODE"],
            "nom": df.iloc[i]["NOM"],
            "dci": df.iloc[i]["DCI1"],
            "ppv": float(df.iloc[i]["PPV"]),
            "type": etiquette,
            "ligne": i,
        })
    return lignes, X.iloc[[i_gen, i_prin]]


def main():
    P = charger_params()
    mlflow.set_tracking_uri(P["projet"]["tracking_uri"])
    client = MlflowClient()
    nom_modele = P["registre"]["nom_modele"]
    alias_prod = P["registre"]["alias_production"]
    alias_stag = P["registre"]["alias_staging"]

    # ------------------------------------------------------------------ #
    # 1. Executions de pipeline acceptees
    # ------------------------------------------------------------------ #
    exp = mlflow.get_experiment_by_name(P["mlflow"]["experience_pipeline"])
    if exp is None:
        raise SystemExit("experimentation medicaments-pipeline introuvable : "
                         "lancez d'abord le pipeline")
    runs = mlflow.search_runs(
        [exp.experiment_id],
        filter_string="tags.statut = 'accepte'",
        order_by=["metrics.f1 DESC"],
    )
    if runs.empty:
        raise SystemExit("aucune execution acceptee : le pipeline n'a jamais passe "
                         "la regle de validation")
    print("executions de pipeline acceptees :")
    for _, r in runs.iterrows():
        print(f"  {r['tags.algorithme']:9s} F1={r['metrics.f1']:.4f} "
              f"run_id={r['run_id']}")

    # On garde le MEILLEUR run et le meilleur run d'un AUTRE algorithme
    # (= le reglage volontairement plus simple, qui passe aussi le seuil).
    meilleure = runs.iloc[0]
    autres = runs[runs["tags.algorithme"] != meilleure["tags.algorithme"]]
    if autres.empty:
        raise SystemExit("il faut au moins deux algorithmes differents acceptes "
                         "pour alimenter le registre")
    autre = autres.iloc[0]
    print()
    print(f"v1 (meilleur reglage)  : {meilleure['tags.algorithme']} "
          f"F1={meilleure['metrics.f1']:.4f} run={meilleure['run_id']}")
    print(f"v2 (reglage plus simple): {autre['tags.algorithme']} "
          f"F1={autre['metrics.f1']:.4f} run={autre['run_id']}")

    # ------------------------------------------------------------------ #
    # 2. Enregistrement des deux versions (sans dupliquer)
    # ------------------------------------------------------------------ #
    def enregistrer(algo, f1):
        """Renvoie la version correspondant a (algorithme, F1), ou la cree.

        On reutilise une version deja presente si elle porte le meme
        algorithme et le meme F1 : le registre reste lisible (deux versions
        : la meilleure et la plus simple) au lieu d'empiler des doublons.
        """
        for v in client.search_model_versions(f"name='{nom_modele}'"):
            try:
                source = client.get_run(v.run_id)
            except Exception:
                continue
            if (source.data.tags.get("algorithme") == algo
                    and abs(source.data.metrics.get("f1", -1) - f1) < 1e-9):
                return v
        return None

    mv1 = enregistrer(meilleure["tags.algorithme"], meilleure["metrics.f1"])
    if mv1 is None:
        mv1 = mlflow.register_model(f"runs:/{meilleure['run_id']}/model", nom_modele)
        print(f"version {mv1.version} creee pour le run {meilleure['run_id']}")
    else:
        print(f"version {mv1.version} deja presente pour le run {mv1.run_id} "
              f"(reutilisee)")

    mv2 = enregistrer(autre["tags.algorithme"], autre["metrics.f1"])
    if mv2 is None:
        mv2 = mlflow.register_model(f"runs:/{autre['run_id']}/model", nom_modele)
        print(f"version {mv2.version} creee pour le run {autre['run_id']}")
    else:
        print(f"version {mv2.version} deja presente pour le run {mv2.run_id} "
              f"(reutilisee)")

    print(f"\nversion {mv1.version} : {meilleure['tags.algorithme']} "
          f"F1={meilleure['metrics.f1']:.4f} (run {mv1.run_id})")
    print(f"version {mv2.version} : {autre['tags.algorithme']} "
          f"F1={autre['metrics.f1']:.4f} (run {mv2.run_id})")

    # ------------------------------------------------------------------ #
    # 3. Alias + description
    # ------------------------------------------------------------------ #
    client.set_registered_model_alias(nom_modele, alias_prod, mv1.version)
    client.set_registered_model_alias(nom_modele, alias_stag, mv2.version)
    client.update_model_version(
        nom_modele, mv1.version,
        description=(f"Modele de reference - generique vs princeps. "
                     f"F1={meilleure['metrics.f1']:.4f} sur le jeu de test "
                     f"(1 480 lignes), jeu CNOPS 2014, seuil de validation "
                     f"{P['validation']['seuil_f1']}. Valide par Laribi Taha."))
    print(f"\nalias {alias_prod} -> version {mv1.version}")
    print(f"alias {alias_stag} -> version {mv2.version}")

    print("\nversions du registre :")
    for v in client.search_model_versions(f"name='{nom_modele}'"):
        print(f"  version {v.version} | run {v.run_id} | "
              f"description : {(v.description or '-')[:70]}")

    # ------------------------------------------------------------------ #
    # 4. Chargement PAR ALIAS et prediction sur deux medicaments reels
    # ------------------------------------------------------------------ #
    df = charger_brut(chemin(P["donnees"]["fichier_brut"]))
    X, _ = construire_variables(df)
    exemples, X_ex = deux_exemples_reels(df, X)

    print("\nexemples reels issus du fichier :")
    for e in exemples:
        print(f"  {e['type']:9s} | code {e['code']} | {e['nom']} | "
              f"DCI {e['dci']} | PPV {e['ppv']:.2f} DH")

    # --- LE CODE DE CHARGEMENT : identique du debut a la fin du script ---
    modele = mlflow.pyfunc.load_model(f"models:/{nom_modele}@{alias_prod}")
    predictions = modele.predict(X_ex)
    # ------------------------------------------------------------------ #

    version_servie = client.get_model_version_by_alias(nom_modele, alias_prod).version
    print(f"\nalias {alias_prod} -> version {version_servie}")
    for e, p in zip(exemples, predictions):
        attendu = 1 if e["type"] == "generique" else 0
        print(f"  {e['nom'][:30]:32s} -> {int(p)}  (attendu {attendu}) "
              f"{'OK' if int(p) == attendu else 'differe'}")

    # ------------------------------------------------------------------ #
    # 5. PROMOTION puis RETOUR ARRIERE
    # ------------------------------------------------------------------ #
    print("\n" + "=" * 78)
    print("PROMOTION : l'alias production passe sur la version candidate")
    print("=" * 78)
    client.set_registered_model_alias(nom_modele, alias_prod, mv2.version)
    modele = mlflow.pyfunc.load_model(f"models:/{nom_modele}@{alias_prod}")
    predictions = modele.predict(X_ex)
    v = client.get_model_version_by_alias(nom_modele, alias_prod)
    print(f"  alias {alias_prod} -> version {v.version} "
          f"(F1 {autre['metrics.f1']:.4f})")
    for e, p in zip(exemples, predictions):
        print(f"  {e['nom'][:30]:32s} -> {int(p)}")
    print("  le code de chargement n'a pas change d'une ligne : seule l'alias a bouge")

    print("\n" + "=" * 78)
    print("RETOUR ARRIERE : l'alias production revient a la version precedente")
    print("=" * 78)
    client.set_registered_model_alias(nom_modele, alias_prod, mv1.version)
    modele = mlflow.pyfunc.load_model(f"models:/{nom_modele}@{alias_prod}")
    predictions = modele.predict(X_ex)
    v = client.get_model_version_by_alias(nom_modele, alias_prod)
    print(f"  alias {alias_prod} -> version {v.version} "
          f"(F1 {meilleure['metrics.f1']:.4f})")
    for e, p in zip(exemples, predictions):
        print(f"  {e['nom'][:30]:32s} -> {int(p)}")
    print("  aucune reconstruction, aucun redeploiement : l'alias suffit")

    # --- rappel de l'etat final du registre -----------------------------
    print("\n" + "=" * 78)
    print("ETAT FINAL DU REGISTRE")
    print("=" * 78)
    # Le modele enregistre porte un dictionnaire alias -> version.
    enregistre = client.get_registered_model(nom_modele)
    for version in client.search_model_versions(f"name='{nom_modele}'"):
        alias_de_version = [a for a, v in (enregistre.aliases or {}).items()
                            if str(v) == str(version.version)]
        print(f"  version {version.version} | run {version.run_id} | "
              f"alias : {', '.join(alias_de_version) if alias_de_version else '-'} | "
              f"description : {(version.description or '-')[:50]}")
    log("phase D terminee")


if __name__ == "__main__":
    main()

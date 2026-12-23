"""Contrat de données ANRT. Aucun remplissage des valeurs absentes par zéro."""
from __future__ import annotations

import json
import re
import urllib.request
from pathlib import Path
from urllib.parse import urlparse

import numpy as np
import pandas as pd
from openpyxl import load_workbook

from maroc_connect.common import ROOT, digest, read_json, utcnow, write_json

CATALOG = "https://www.data.gov.ma/data/api/3/action/package_show?id=parc-de-l-internet-2006-2022"
SOURCE_PAGE = "https://www.data.gov.ma/data/fr/dataset/parc-de-l-internet-2006-2022"


def acquire(root: Path = ROOT) -> dict:
    """Ne modifie pas les fichiers si le contenu n'a pas changé."""
    raw = root / "data/raw"
    raw.mkdir(parents=True, exist_ok=True)
    # Le catalogue public refuse le User-Agent par défaut de certains clients HTTP.
    # urllib est accepté par le portail et conserve son identité standard.
    with urllib.request.urlopen(CATALOG, timeout=45) as response:
        payload = json.load(response)
    if not payload.get("success"):
        raise ValueError("Le catalogue CKAN refuse la requête.")
    dataset = payload["result"]
    resource = next(r for r in dataset["resources"] if str(r.get("format", "")).upper() == "XLSX")
    url = resource["url"]
    parsed = urlparse(url)
    if parsed.scheme != "https" or parsed.hostname not in {"data.gov.ma", "www.data.gov.ma"}:
        raise ValueError("Ressource extérieure au domaine autorisé.")
    with urllib.request.urlopen(url, timeout=45) as response:
        final = urlparse(response.geturl())
        if final.scheme != "https" or final.hostname not in {"data.gov.ma", "www.data.gov.ma"}:
            raise ValueError("Redirection de ressource extérieure au domaine autorisé.")
        content = response.read(10_000_001)
    if not content.startswith(b"PK") or len(content) > 10_000_000:
        raise ValueError("Ressource XLSX invalide ou trop volumineuse.")
    target = raw / "parc_internet.xlsx"
    import hashlib
    sha = hashlib.sha256(content).hexdigest()
    if target.exists() and digest(target) == sha and (raw / "source.json").exists():
        return {"changed": False, **read_json(raw / "source.json")}
    manifest = {
        "dataset_id": dataset["id"], "title": dataset["title"], "license": dataset.get("license_id"),
        "source_page": SOURCE_PAGE, "resource_url": str(url), "resource_id": resource["id"],
        "resource_modified": resource.get("last_modified"), "retrieved_at": utcnow(),
        "sha256": sha, "bytes": len(content),
    }
    # Snapshot immuable : les versions déjà acquises restent disponibles.
    snapshot = raw / "snapshots" / f"{sha}.xlsx"
    snapshot.parent.mkdir(exist_ok=True)
    if not snapshot.exists():
        snapshot.write_bytes(content)
    temporary = target.with_suffix(".tmp")
    temporary.write_bytes(content)
    temporary.replace(target)
    write_json(raw / "source.json", manifest)
    return {"changed": True, **manifest}


def validate_series(frame: pd.DataFrame) -> None:
    if len(frame) < 52:
        raise ValueError("Historique insuffisant : au moins 52 trimestres requis.")
    if frame["quarter"].duplicated().any():
        raise ValueError("Trimestre dupliqué.")
    periods = pd.PeriodIndex(frame["quarter"], freq="Q")
    expected = pd.period_range(periods[0], periods[-1], freq="Q")
    if not periods.equals(expected):
        raise ValueError("Trimestres absents ou désordonnés.")
    values = frame["subscriptions"].to_numpy(dtype=float)
    if not np.isfinite(values).all() or (values <= 0).any():
        raise ValueError("Parc global absent, non fini ou non positif.")


def prepare(root: Path = ROOT) -> dict:
    path = root / "data/raw/parc_internet.xlsx"
    manifest = read_json(root / "data/raw/source.json")
    if digest(path) != manifest["sha256"]:
        raise ValueError("L'empreinte du classeur diffère du manifeste de provenance.")
    book = load_workbook(path, read_only=True, data_only=True)
    try:
        if "Parc_Internet" not in book.sheetnames:
            raise ValueError("Feuille Parc_Internet absente : évolution du schéma source.")
        rows = list(book["Parc_Internet"].values)
    finally:
        book.close()
    dictionary = {str(row[0]): str(row[1]) for row in rows[:19] if row[0] and row[1]}
    if "global" not in dictionary.get("Q", "").lower() or "milliers" not in dictionary["Q"].lower():
        raise ValueError("La définition ou l'unité du parc global Q a changé.")
    header_indices = [i for i, row in enumerate(rows) if str(row[0]).startswith("Période")]
    if len(header_indices) != 1:
        raise ValueError("En-tête ANRT introuvable ou ambigu.")
    index = header_indices[0]
    header = list(rows[index])
    column = header.index("Q")
    observations = []
    for excel_row, row in enumerate(rows[index + 1:], index + 2):
        if row[0] is None:
            continue
        match = re.fullmatch(r"T([1-4])-(\d{4})", str(row[0]).strip())
        if not match:
            raise ValueError(f"Période inconnue à la ligne {excel_row} : {row[0]}")
        raw_value = row[column]
        if not isinstance(raw_value, (int, float)) or isinstance(raw_value, bool):
            raise ValueError(f"Parc global non numérique à la ligne {excel_row}.")
        quarter = f"{match[2]}Q{match[1]}"
        observations.append({"quarter": quarter, "subscriptions": float(raw_value) * 1000})
    frame = pd.DataFrame(observations)
    validate_series(frame)
    target = root / "data/processed/series.csv"
    target.parent.mkdir(parents=True, exist_ok=True)
    frame.to_csv(target, index=False)
    audit = {
        "source_sha256": manifest["sha256"], "rows": len(frame), "first_quarter": frame.quarter.iloc[0],
        "last_quarter": frame.quarter.iloc[-1], "last_subscriptions": float(frame.subscriptions.iloc[-1]),
        "source_column": "Q", "source_unit": "milliers d'abonnements", "output_unit": "abonnements",
        "missing_target": 0, "duplicate_quarters": 0, "contiguous": True,
        "series_dictionary": dictionary,
        "limitations": ["Abonnements et non personnes uniques.", "Les observations trimestrielles sont corrélées et ne sont pas des échantillons indépendants.",
                         "Le fichier courant peut réviser le passé : les backtests ne sont pas des archives de publication."],
    }
    write_json(root / "reports/data-audit.json", audit)
    return audit


def load_series(root: Path = ROOT) -> pd.DataFrame:
    frame = pd.read_csv(root / "data/processed/series.csv")
    validate_series(frame)
    return frame

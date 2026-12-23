"""
Generation du compte rendu PDF du TP de synthese - Projet Medicaments.

Le document est produit avec ReportLab (platypus) a partir :
  * des sorties de terminal capturees dans captures/
  * des captures d'ecran de l'interface MLflow (screenshots/)
  * des artefacts produits par le pipeline (reports/)

Usage :  python scripts/generer_rapport.py
"""

import csv
import json
import os
import platform
import subprocess
import sys
import textwrap
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER, TA_JUSTIFY, TA_LEFT
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import mm
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (BaseDocTemplate, Frame, Image, KeepTogether,
                                NextPageTemplate, PageBreak, PageTemplate,
                                Paragraph, Preformatted, Spacer, Table,
                                TableStyle)

PROJ = os.path.abspath(os.path.join(os.path.dirname(os.path.abspath(__file__)), ".."))
CAP = os.path.join(PROJ, "captures")
SHOT = os.path.join(PROJ, "screenshots")
REP = os.path.join(PROJ, "reports")

AUTEUR = "Laribi Taha"
TITRE = "TP de synthese - Projet Medicaments"
SOUS_TITRE = "Des donnees reelles (CNOPS) au modele servi"

BLEU = colors.HexColor("#1F4E79")
BLEU_CLAIR = colors.HexColor("#DCE6F1")
GRIS = colors.HexColor("#F2F2F2")
NOIR = colors.HexColor("#1A1A1A")
TERMINAL = colors.HexColor("#101418")
VERT = colors.HexColor("#1E7A46")
ROUGE = colors.HexColor("#A6192E")

# --------------------------------------------------------------------------- #
# Polices
# --------------------------------------------------------------------------- #
def installer_polices():
    """Enregistre une police texte avec accents et une police monospace."""
    texte = None
    for nom, chemin in (("Arial", r"C:\Windows\Fonts\arial.ttf"),
                        ("Verdana", r"C:\Windows\Fonts\verdana.ttf")):
        if os.path.exists(chemin):
            try:
                pdfmetrics.registerFont(TTFont(nom, chemin))
                texte = nom
                break
            except Exception:
                pass
    mono = None
    for nom, chemin in (("Consolas", r"C:\Windows\Fonts\consola.ttf"),
                        ("Couri", r"C:\Windows\Fonts\cour.ttf")):
        if os.path.exists(chemin):
            try:
                pdfmetrics.registerFont(TTFont(nom, chemin))
                mono = nom
                break
            except Exception:
                pass
    return texte or "Helvetica", mono or "Courier"


POLICE, POLICE_MONO = installer_polices()


def v(*args):
    """Version des chaines avec accents pour le texte courant."""
    return " ".join(str(a) for a in args)


# --------------------------------------------------------------------------- #
# Styles
# --------------------------------------------------------------------------- #
def styles():
    base = getSampleStyleSheet()
    s = {}
    s["cover_titre"] = ParagraphStyle("ct", parent=base["Title"], fontName=POLICE,
                                      fontSize=26, leading=32, textColor=BLEU,
                                      spaceAfter=10)
    s["cover_sous"] = ParagraphStyle("cs", parent=base["Normal"], fontName=POLICE,
                                     fontSize=14, leading=20, textColor=NOIR,
                                     alignment=TA_CENTER, spaceAfter=6)
    s["h1"] = ParagraphStyle("h1", parent=base["Heading1"], fontName=POLICE,
                             fontSize=16, leading=20, textColor=BLEU,
                             spaceBefore=10, spaceAfter=8)
    s["h2"] = ParagraphStyle("h2", parent=base["Heading2"], fontName=POLICE,
                             fontSize=12.5, leading=16, textColor=colors.HexColor("#2E6E8E"),
                             spaceBefore=9, spaceAfter=5)
    s["h3"] = ParagraphStyle("h3", parent=base["Heading3"], fontName=POLICE,
                             fontSize=10.8, leading=14, textColor=NOIR,
                             spaceBefore=7, spaceAfter=3)
    s["body"] = ParagraphStyle("body", parent=base["BodyText"], fontName=POLICE,
                               fontSize=9.6, leading=13.6, alignment=TA_JUSTIFY,
                               spaceAfter=5)
    s["petit"] = ParagraphStyle("petit", parent=base["BodyText"], fontName=POLICE,
                                fontSize=8.2, leading=11, textColor=colors.HexColor("#444444"),
                                alignment=TA_JUSTIFY, spaceAfter=4)
    s["legende"] = ParagraphStyle("leg", parent=base["BodyText"], fontName=POLICE,
                                  fontSize=8.4, leading=11, textColor=colors.HexColor("#2E6E8E"),
                                  alignment=TA_CENTER, spaceBefore=2, spaceAfter=9)
    s["code"] = ParagraphStyle("code", parent=base["Code"], fontName=POLICE_MONO,
                               fontSize=6.6, leading=8.1, textColor=colors.white,
                               backColor=TERMINAL, borderPadding=5, spaceAfter=2)
    s["term"] = ParagraphStyle("term", parent=base["Code"], fontName=POLICE_MONO,
                               fontSize=5.9, leading=7.2, textColor=colors.HexColor("#C8E6C9"),
                               backColor=TERMINAL, borderPadding=5, spaceAfter=2)
    s["cell"] = ParagraphStyle("cell", parent=base["BodyText"], fontName=POLICE,
                               fontSize=8, leading=10, spaceAfter=0)
    s["cellb"] = ParagraphStyle("cellb", parent=base["BodyText"], fontName=POLICE,
                                fontSize=8, leading=10, textColor=colors.white,
                                spaceAfter=0)
    s["toc"] = ParagraphStyle("toc", parent=base["BodyText"], fontName=POLICE,
                              fontSize=10, leading=17, spaceAfter=0)
    return s


S = styles()


# --------------------------------------------------------------------------- #
# Blocs reutilisables
# --------------------------------------------------------------------------- #
def titre(niveau, texte):
    return Paragraph(texte, S[f"h{niveau}"])


def para(texte, style="body"):
    return Paragraph(texte, S[style])


def ajouter(story, elements):
    """Ajoute au flux soit un element, soit une liste d'elements."""
    if isinstance(elements, list):
        story.extend(elements)
    else:
        story.append(elements)


def _bloc_sombre(lignes, style_code, colonnes=1):
    """Encadre du texte monospace sur fond sombre, en blocs tenant dans une page."""
    if not lignes:
        return []
    if colonnes == 1:
        morceaux = [lignes[i:i + 76] for i in range(0, len(lignes), 76)] or [[]]
    else:
        morceaux = [lignes[i:i + 100] for i in range(0, len(lignes), 100)] or [[]]
    flux = []
    for i, bloc in enumerate(morceaux):
        if colonnes == 1:
            cellules = [[Preformatted("\n".join(bloc), style_code)]]
            largeurs = [168 * mm]
        else:
            milieu = (len(bloc) + 1) // 2
            cellules = [[Preformatted("\n".join(bloc[:milieu]), style_code),
                         Preformatted("\n".join(bloc[milieu:]), style_code)]]
            largeurs = [84 * mm, 84 * mm]
        t = Table(cellules, colWidths=largeurs, hAlign="LEFT")
        style = [
            ("BACKGROUND", (0, 0), (-1, -1), TERMINAL),
            ("VALIGN", (0, 0), (-1, -1), "TOP"),
            ("LEFTPADDING", (0, 0), (-1, -1), 5),
            ("RIGHTPADDING", (0, 0), (-1, -1), 5),
            ("TOPPADDING", (0, 0), (-1, -1), 5),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
        ]
        if colonnes == 2:
            style.append(("LINEBEFORE", (1, 0), (1, 0), 0.4, colors.HexColor("#3A4450")))
        t.setStyle(TableStyle(style))
        if i:
            flux.append(Spacer(1, 2.5 * mm))
        flux.append(t)
    return flux


def terminal(fichier, max_lignes=None, debut=0):
    """Bloc terminal : sortie reelle capturee, fond sombre."""
    chemin = os.path.join(CAP, fichier)
    if not os.path.exists(chemin):
        return [para(f"(capture {fichier} absente)", "petit")]
    with open(chemin, "r", encoding="utf-8", errors="replace") as f:
        lignes = f.read().splitlines()
    lignes = lignes[debut:]
    if max_lignes:
        lignes = lignes[:max_lignes]
    return _bloc_sombre(lignes, S["term"])


def terminal_code(chemin_absolu, debut=0, max_lignes=None):
    if not os.path.exists(chemin_absolu):
        return [para("(fichier absent)", "petit")]
    with open(chemin_absolu, "r", encoding="utf-8", errors="replace") as f:
        lignes = f.read().splitlines()
    lignes = lignes[debut:]
    if max_lignes:
        lignes = lignes[:max_lignes]
    return _bloc_sombre(lignes, S["code"])


def capture(nom, legende, largeur=168 * mm):
    chemin = os.path.join(SHOT, nom)
    if not os.path.exists(chemin):
        return para(f"(capture d'ecran {nom} absente)", "petit")
    from PIL import Image as PILImage
    with PILImage.open(chemin) as im:
        w, h = im.size
    hauteur = largeur * h / w
    if hauteur > 190 * mm:
        hauteur = 190 * mm
        largeur = hauteur * w / h
    return KeepTogether([Image(chemin, width=largeur, height=hauteur),
                         para(legende, "legende")])


def tableau(entetes, lignes, largeurs=None, taille=8):
    data = [[Paragraph(f"<b>{e}</b>", S["cellb"]) for e in entetes]]
    for ligne in lignes:
        data.append([Paragraph(str(c), S["cell"]) for c in ligne])
    t = Table(data, colWidths=largeurs, repeatRows=1, hAlign="LEFT")
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, 0), BLEU),
        ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
        ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#9BB7D4")),
        ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, GRIS]),
        ("TOPPADDING", (0, 0), (-1, -1), 3),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ("LEFTPADDING", (0, 0), (-1, -1), 4),
        ("RIGHTPADDING", (0, 0), (-1, -1), 4),
    ]))
    return t


def encadre(texte, couleur=colors.HexColor("#2E6E8E"), fond=BLEU_CLAIR):
    t = Table([[Paragraph(texte, S["body"])]], hAlign="LEFT")
    t.setStyle(TableStyle([
        ("BACKGROUND", (0, 0), (-1, -1), fond),
        ("BOX", (0, 0), (-1, -1), 0.8, couleur),
        ("LEFTPADDING", (0, 0), (-1, -1), 7),
        ("RIGHTPADDING", (0, 0), (-1, -1), 7),
        ("TOPPADDING", (0, 0), (-1, -1), 5),
        ("BOTTOMPADDING", (0, 0), (-1, -1), 5),
    ]))
    return t


# --------------------------------------------------------------------------- #
# Donnees du projet
# --------------------------------------------------------------------------- #
def versions():
    d = {}
    try:
        d["python"] = platform.python_version()
    except Exception:
        d["python"] = "3.11"
    for cle, code in (("mlflow", "import mlflow;print(mlflow.__version__)"),
                      ("scikit-learn", "import sklearn;print(sklearn.__version__)"),
                      ("pandas", "import pandas;print(pandas.__version__)"),
                      ("numpy", "import numpy;print(numpy.__version__)"),
                      ("matplotlib", "import matplotlib;print(matplotlib.__version__)")):
        try:
            out = subprocess.run([sys.executable, "-c", code], capture_output=True,
                                 text=True, timeout=90).stdout.strip()
            d[cle] = out
        except Exception:
            d[cle] = "?"
    d["systeme"] = f"{platform.system()} {platform.release()} ({platform.machine()})"
    d["poste"] = os.environ.get("COMPUTERNAME", "poste")
    return d


def tableau_algo():
    chemin = os.path.join(REP, "comparaison_algorithmes.csv")
    if not os.path.exists(chemin):
        return []
    with open(chemin, encoding="utf-8") as f:
        lignes = list(csv.DictReader(f))
    return lignes


def metriques():
    chemin = os.path.join(REP, "metrics.json")
    if os.path.exists(chemin):
        with open(chemin, encoding="utf-8") as f:
            return json.load(f)
    return {}


# --------------------------------------------------------------------------- #
# Mise en page
# --------------------------------------------------------------------------- #
class Document(BaseDocTemplate):
    def __init__(self, chemin, **kw):
        super().__init__(chemin, pagesize=A4, leftMargin=18 * mm, rightMargin=18 * mm,
                         topMargin=20 * mm, bottomMargin=18 * mm, **kw)
        cadre = Frame(self.leftMargin, self.bottomMargin, self.width, self.height,
                      id="normal")
        self.addPageTemplates([PageTemplate(id="normal", frames=[cadre],
                                            onPage=self.pied_de_page)])

    def pied_de_page(self, canevas, doc):
        canevas.saveState()
        canevas.setFont(POLICE, 7.6)
        canevas.setFillColor(colors.HexColor("#666666"))
        canevas.drawString(18 * mm, 10 * mm,
                           f"{AUTEUR}  -  {TITRE}  -  Projet Medicaments (CNOPS)")
        canevas.drawRightString(A4[0] - 18 * mm, 10 * mm, f"page {doc.page}")
        canevas.setStrokeColor(colors.HexColor("#BFCFE0"))
        canevas.setLineWidth(0.5)
        canevas.line(18 * mm, 13.5 * mm, A4[0] - 18 * mm, 13.5 * mm)
        canevas.restoreState()


# --------------------------------------------------------------------------- #
# Contenu
# --------------------------------------------------------------------------- #
def page_de_garde(S, story):
    story.append(Spacer(1, 26 * mm))
    story.append(Paragraph("DEPLOIEMENT D'APPLICATIONS INTELLIGENTES &ndash; MLOps", S["cover_sous"]))
    story.append(Spacer(1, 6 * mm))
    story.append(Paragraph(TITRE, S["cover_titre"]))
    story.append(Paragraph(SOUS_TITRE, S["cover_sous"]))
    story.append(Spacer(1, 3 * mm))
    story.append(Paragraph("Synthese des TP 1, 2 et 3 &ndash; projet realise en binome", S["cover_sous"]))
    story.append(Spacer(1, 14 * mm))
    V = versions()
    story.append(tableau(
        ["Rubrique", "Valeur"],
        [["Auteur", f"<b>{AUTEUR}</b>"],
         ["Groupe / binome", "Laribi Taha"],
         ["Date de realisation", datetime.now().strftime("%d / %m / %Y")],
         ["Poste de travail", V["poste"]],
         ["Systeme d'exploitation", V["systeme"]],
         ["Python", V["python"]],
         ["MLflow", V["mlflow"]],
         ["scikit-learn", V["scikit-learn"]],
         ["pandas", V["pandas"]],
         ["numpy", V["numpy"]],
         ["Serveur de suivi", "MLflow local, port 5000, base SQLite (mlflow.db)"],
         ["Service d'inference", "mlflow models serve, port 8000"],
         ["Jeu de donnees", "Referentiel des medicaments CNOPS 2014 (data.gov.ma)"]],
        largeurs=[52 * mm, 116 * mm]))
    story.append(Spacer(1, 10 * mm))
    story.append(encadre(
        "<b>Resume.</b> Le projet predit, a partir des seules informations de prix, "
        "de dosage et de remboursement, si un medicament est un generique (classe 1) "
        "ou un princeps (classe 0). Les donnees reelles (5 917 presentations) sont "
        "telechargees sur le portail Open Data du Maroc, preparees par une fonction "
        "unique, comparees sur sept algorithmes de six familles, entrainees par un "
        "pipeline en trois etapes pilote par params.yaml, soumis a une regle de "
        "validation (F1 &ge; 0,75), enregistres dans un registre avec alias "
        "production / staging, puis servis en HTTP sur le port 8000.",
        couleur=VERT, fond=colors.HexColor("#E4F2E9")))
    story.append(PageBreak())


def sommaire(S, story):
    story.append(titre(1, "Sommaire"))
    entrees = [
        ("1.", "Contexte, mission et donnees"),
        ("2.", "Phase A &ndash; Recuperation, exploration et preparation des donnees"),
        ("3.", "Phase B &ndash; Comparaison des algorithmes et tracabilite MLflow"),
        ("4.", "Phase C &ndash; Pipeline reproductible et regle de validation"),
        ("5.", "Phase D &ndash; Signature, registre, alias et service HTTP"),
        ("6.", "Tableau de synthese des algorithmes et justification du choix"),
        ("7.", "Difficultes rencontrees : erreur, cause, correction"),
        ("8.", "Reponses aux questions de reflexion"),
        ("9.", "Defis bonus realises"),
        ("10.", "Annexe &ndash; code complet du projet"),
    ]
    lignes = [[f"<b>{n}</b>", t] for n, t in entrees]
    t = Table(lignes, colWidths=[12 * mm, 156 * mm], hAlign="LEFT")
    t.setStyle(TableStyle([("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
                           ("TOPPADDING", (0, 0), (-1, -1), 6),
                           ("BOTTOMPADDING", (0, 0), (-1, -1), 6)]))
    story.append(t)
    story.append(Spacer(1, 8 * mm))
    story.append(titre(2, "Arbreorescence du projet"))
    ajouter(story, terminal_code(os.path.join(PROJ, "scripts", "arborescence.txt")))
    story.append(PageBreak())


def section_contexte(S, story):
    story.append(titre(1, "1. Contexte, mission et donnees"))
    story.append(titre(2, "1.1 La mission"))
    story.append(para(
        "La CNOPS (Caisse Nationale des Organismes de Prevoyance Sociale) publie sur "
        "<b>data.gov.ma</b> son referentiel des medicaments : pour chaque presentation "
        "commercialisee, le nom, la molecule (DCI), le dosage, la forme, les prix et le "
        "taux de remboursement. Chaque ligne indique aussi si le medicament est un "
        "<i>princeps</i> (medicament d'origine) ou un <i>generique</i> (copie autorisee, "
        "en general moins chere)."))
    story.append(para(
        "Le modele a construire predit, <b>a partir des seules informations de prix, de "
        "dosage et de remboursement</b>, si un medicament est un generique (classe 1) ou "
        "un princeps (classe 0), puis il est livre comme un vrai produit : suivi des "
        "essais, pipeline reproductible, version enregistree, alias de production, "
        "service HTTP."))
    story.append(titre(2, "1.2 Source, licence et caracteristiques du fichier"))
    story.append(tableau(
        ["Element", "Valeur"],
        [["Portail", "https://data.gov.ma (Portail de l'Open Data au Maroc)"],
         ["Jeu de donnees", "Referentiel des medicaments - producteur : CNOPS"],
         ["Ressource", "ref-des-medicaments-cnops-2014.xlsx (format XLSX)"],
         ["Taille du fichier", "530 243 octets"],
         ["Empreinte MD5", "68a57c72d5eeb4c5256fba3322393d32"],
         ["Licence", "Open Data Commons Open Database License (ODbL)"],
         ["Producteur", "Caisse Nationale des Organismes de Prevoyance Sociale (CNOPS)"],
         ["Derniere modification (fiche portail)", "13 decembre 2021, 16:26 (TU)"],
         ["Cree le", "21 juillet 2014, 08:57 (TU)"],
         ["Contenu", "5 917 lignes, 12 colonnes, une ligne par presentation"],
         ["URL de telechargement",
          "https://data.gov.ma/data/fr/dataset/2cdfd9f4-289d-4e9a-8998-50bd03f8e874/"
          "resource/094733f5-5434-4163-b837-df0e7b665127/download/"
          "ref-des-medicaments-cnops-2014.xlsx"]],
        largeurs=[48 * mm, 120 * mm]))
    story.append(Spacer(1, 3 * mm))
    story.append(para(
        "Le fichier est place tel quel dans <b>data/brut/</b> et n'est jamais modifie : "
        "le pipeline verifie sa taille et son empreinte MD5 avant toute lecture, et "
        "refuse de demarrer si l'une des deux ne correspond plus."))
    story.append(titre(2, "1.3 Verification du fichier telecharge"))
    ajouter(story, terminal("01_exploration.txt", max_lignes=26))
    story.append(para(
        "<b>Interpretation.</b> Le fichier telecharge est conforme au cahier des charges : "
        "530 243 octets et MD5 68a57c72d5eeb4c5256fba3322393d32, exactement les valeurs "
        "annoncees. La verification est rejouee a chaque execution du pipeline (etape de "
        "preparation), ce qui garantit qu'aucune transformation accidentelle du fichier "
        "brut ne peut passer inapercue.", "petit"))
    story.append(PageBreak())


def section_phase_a(S, story):
    story.append(titre(1, "2. Phase A &ndash; Recuperation, exploration et preparation"))
    story.append(titre(2, "2.1 Commande d'exploration et sortie complete"))
    story.append(para(
        "L'environnement virtuel est cree, les dependances installees, puis le script "
        "<b>src/explorer.py</b> est execute. Il affiche les dimensions, les colonnes, les "
        "valeurs manquantes, la repartition de la cible, la repartition des taux de "
        "remboursement, les statistiques des prix et le nombre de molecules."))
    ajouter(story, terminal("01_exploration.txt", debut=26))
    story.append(para(
        "<b>Interpretation.</b> Tous les points de controle de l'enonce sont atteints : "
        "5 917 lignes et 12 colonnes ; 3 031 princeps et 2 886 generiques (classes presque "
        "equilibrees) ; 181 valeurs manquantes dans DOSAGE1 et 171 dans UNITE_DOSAGE1, "
        "aucune ailleurs ; 3 940 lignes a 70 % et 1 977 a 0 % ; prix public median 65,40 DH "
        "et maximum 38 480 DH ; 1 134 molecules distinctes.", "petit"))
    story.append(PageBreak())

    story.append(titre(2, "2.2 Traitement des valeurs sensibles : les quatre decisions"))
    story.append(tableau(
        ["Cas", "Constat sur les donnees", "Traitement retenu", "Justification"],
        [["Valeurs manquantes",
          "181 dosages (3,06 %) et 171 unites (2,89 %) manquants",
          "Dosage : premiere composante, virgule francaise -> point, reste NaN -> 0. "
          "Unite : indicateur binaire <i>est_en_mg</i> (0/1)",
          "On ne perd pas la ligne et on n'invente pas de valeur : un dosage composite "
          "(<i>0.01 / 4</i>) devient 0.01, son ordre de grandeur ; l'information "
          "« exprime en mg » est conservee sans valeur manquante."],
         ["Dosages non numeriques",
          "761 valeurs non numeriques : virgule decimale (<i>0,25</i>) ou dosage "
          "composite (<i>0.01 / 4</i>)",
          "<i>to_numeric</i> apres normalisation ; nombre de composantes conserve dans "
          "<i>n_dosages</i>",
          "761 lignes (12,9 %) auraient ete perdues si l'on avait ecarte toute valeur "
          "non numerique."],
         ["Taux de remboursement",
          "Texte <i>70%</i> ou <i>0%</i>",
          "Conversion en flottant 0.70 / 0.00",
          "Une variable binaire propre, directement exploitable par tous les "
          "algorithmes."],
         ["Prix nuls",
          "PPV = 0 pour 208 lignes, PH = 0 pour 421, PRIX_BR = 0 pour 27",
          "Division protegee : denominateur remplace par NaN, resultat neutralise ; "
          "<i>log_ppv</i> sur PPV non negatif",
          "<b>Attention aux divisions</b> (indice de l'enonce) : sans protection, "
          "PPV = 0 produirait une division par zero (infini) qui ferait exploser "
          "l'entrainement et fausserait la mise a l'echelle."]],
        largeurs=[26 * mm, 42 * mm, 48 * mm, 52 * mm]))
    story.append(Spacer(1, 3 * mm))
    story.append(titre(2, "2.3 La fonction unique de preparation"))
    story.append(para(
        "Le traitement est ecrit <b>une seule fois</b>, dans "
        "<b>src/variables.py</b> (<i>construire_variables()</i>). C'est la meme fonction "
        "qui est appelee par la comparaison d'algorithmes (Phase B) et par le pipeline "
        "(Phase C) : il est donc impossible que les deux phases n'aient pas traite les "
        "donnees de la meme facon."))
    story.append(para(
        "Le tableau final comporte <b>19 variables numeriques</b> (toutes en float64) dont "
        "<b>14 variables construites</b> par le binome, pour un minimum de 7 variables "
        "dont 2 construites impose par l'enonce. La cible n'entre dans aucune variable."))
    story.append(tableau(
        ["Variable", "Type", "Origine", "Signification"],
        [["ppv", "double", "origine", "Prix public de vente (DH)"],
         ["ph", "double", "origine", "Prix hospital (DH)"],
         ["prix_br", "double", "origine", "Prix servant de base au remboursement (DH)"],
         ["dosage_principal", "double", "origine", "Dosage numerique (1re composante)"],
         ["taux_remb", "double", "origine", "Taux de remboursement : 0.70 ou 0.00"],
         ["log_ppv", "double", "construite", "log(1 + PPV) : comprime l'echelle des prix"],
         ["remise_ph", "double", "construite", "PH / PPV : remise de l'hopital"],
         ["remise_br", "double", "construite", "PRIX_BR / PPV : base / prix public"],
         ["n_unites", "double", "construite", "Nombre d'unites du conditionnement (texte)"],
         ["n_dosages", "double", "construite", "Nombre de composantes du dosage (texte)"],
         ["est_en_mg", "double", "construite", "L'unite de dosage contient « MG »"],
         ["n_dci", "double", "construite", "Nb de presentations de la meme molecule"],
         ["n_gen_dci", "double", "construite", "Nb de generiques de la meme molecule"],
         ["n_prin_dci", "double", "construite", "Nb de princeps de la meme molecule"],
         ["part_gen_dci", "double", "construite", "n_gen_dci / n_dci"],
         ["n_labo_dci", "double", "construite", "Nb de laboratoires de la meme molecule"],
         ["a_princeps_dci", "double", "construite", "La molecule a-t-elle un princeps ?"],
         ["ratio_ppv_prin", "double", "construite", "PPV / PPV du princeps de la molecule"],
         ["rang_prix_dci", "double", "construite", "Rang du prix dans le groupe molecule"]],
        largeurs=[36 * mm, 16 * mm, 20 * mm, 96 * mm]))
    story.append(Spacer(1, 3 * mm))
    story.append(encadre(
        "<b>La piste de l'enonce.</b> « Un generique n'existe que parce que d'autres "
        "laboratoires commercialisent la meme molecule. Quelle information du tableau, "
        "calculee par groupe, traduit cette idee ? » &ndash; La reponse est la famille "
        "de variables <i>par DCI1</i> (n_dci, n_gen_dci, part_gen_dci, n_labo_dci, "
        "ratio_ppv_prin...). La correlation de Pearson entre <i>part_gen_dci</i> et la "
        "cible vaut <b>+0,7331</b>, contre au mieux +0,20 pour une variable simple : "
        "c'est de tres loin la variable la plus predictive du modele."))
    story.append(PageBreak())


def section_phase_b(S, story):
    story.append(titre(1, "3. Phase B &ndash; Comparaison des algorithmes"))
    story.append(para(
        "Le serveur MLflow est demarre dans un terminal dedie, puis le script "
        "<b>src/comparer.py</b> entraine <b>sept algorithmes</b> appartenant a "
        "<b>six familles differentes</b> sur le meme decoupage (25 % de test, graine 42) "
        "et cree un run par algorithme dans l'experimentation imposee "
        "<b>medicaments-exploration</b>. RandomForestClassifier et LightGBM, interdits "
        "par l'enonce, n'apparaissent nulle part dans le projet."))
    story.append(tableau(
        ["Famille", "Algorithme retenu"],
        [["Modele lineaire", "Regression logistique (LogisticRegression)"],
         ["Plus proches voisins", "K plus proches voisins, k = 15 (KNeighborsClassifier)"],
         ["Arbre de decision seul", "Arbre de decision (DecisionTreeClassifier)"],
         ["Boosting de gradient", "HistGradientBoostingClassifier"],
         ["Vecteurs de support", "SVC a noyau RBF"],
         ["Bayesien naif", "Bayesien naif gaussien (GaussianNB)"],
         ["Reseau de neurones simple", "Perceptron multicouche (MLPClassifier)"]],
        largeurs=[50 * mm, 118 * mm]))
    story.append(Spacer(1, 3 * mm))
    story.append(titre(2, "3.1 Mise a l'echelle, sans fuite d'information"))
    story.append(para(
        "Les algorithmes bases sur les distances (KNN) ou sur les marges (SVC, regression "
        "logistique, MLP) exigent des variables a la meme echelle. Ils sont encapsules dans "
        "un <b>Pipeline(StandardScaler, estimateur)</b> : le scaler est ajuste sur le jeu "
        "d'ENTRAINEMENT uniquement, <b>aucune information du jeu de test ne fuit</b> vers "
        "l'entrainement. Les algorithmes insensibles a l'echelle (arbre, boosting, "
        "bayesien naif) sont utilises bruts, sans transformation inutile."))
    story.append(titre(2, "3.2 Commande et sortie du script de comparaison"))
    ajouter(story, terminal("02_comparaison.txt", max_lignes=24))
    story.append(para(
        "<b>Interpretation.</b> Les sept runs sont traces avec le meme decoupage, ce qui "
        "rend la comparaison legitimate. Chaque run journalise des parametres (nom de "
        "l'algorithme, famille, nombre de variables, hyperparametres, mise a l'echelle), "
        "les metriques f1, precision, recall, roc_auc et la duree d'entrainement, ainsi "
        "que deux tags : le jeu de donnees et sa source. Le tableau de synthese produit "
        "est enregistre dans <b>reports/comparaison_algorithmes.csv</b>.", "petit"))
    story.append(PageBreak())

    story.append(titre(2, "3.3 L'interface MLflow : le tableau des runs"))
    story.append(capture("mlflow_01_exploration_runs.png",
                         "Figure 1 - Experimentation <b>medicaments-exploration</b> : les sept "
                         "runs de la Phase B, avec les colonnes de metriques F1, precision, "
                         "rappel et duree d'entrainement."))
    story.append(para(
        "<b>Interpretation.</b> La lecture de l'interface confirme immediatement le "
        "classement du tableau de synthese : le boosting de gradient domine (F1 = 0,9146), "
        "l'arbre de decision le suit de tres pres (0,9134), la regression logistique est "
        "tres en dessous (0,8556) et le bayesien naif echoue (0,6556).", "petit"))
    story.append(titre(2, "3.4 Le tableau de synthese et la justification du choix"))
    lignes = tableau_algo()
    if lignes:
        data = [[Paragraph(f"<b>{e}</b>", S["cellb"]) for e in
                 ["Algorithme", "Famille", "F1", "Precision", "Rappel", "ROC-AUC",
                  "Duree (s)", "Echelle"]]]
        for r in lignes:
            data.append([Paragraph(str(x), S["cell"]) for x in
                         [r["algorithme"], r["famille"], r["f1"], r["precision"],
                          r["recall"], r["roc_auc"], r["duree_s"], r["mise_a_echelle"]]])
        t = Table(data, colWidths=[24 * mm, 34 * mm, 16 * mm, 20 * mm, 16 * mm,
                                   20 * mm, 18 * mm, 20 * mm], repeatRows=1, hAlign="LEFT")
        t.setStyle(TableStyle([
            ("BACKGROUND", (0, 0), (-1, 0), BLEU),
            ("GRID", (0, 0), (-1, -1), 0.4, colors.HexColor("#9BB7D4")),
            ("ROWBACKGROUNDS", (0, 1), (-1, -1), [colors.white, GRIS]),
            ("VALIGN", (0, 0), (-1, -1), "MIDDLE"),
            ("TOPPADDING", (0, 0), (-1, -1), 3),
            ("BOTTOMPADDING", (0, 0), (-1, -1), 3),
        ]))
        story.append(t)
    story.append(Spacer(1, 2 * mm))
    story.append(encadre(
        "<b>Justification par les chiffres (jamais par la reputation de l'algorithme).</b> "
        "Le boosting de gradient (HistGradientBoosting) est retenu : il obtient le "
        "meilleur F1 (0,9146) avec la meilleure precision (0,8861) et un rappel de "
        "0,9449, pour moins d'une seconde d'entrainement, et il passe le seuil de validation de 0,75 "
        "avec une large marge. L'arbre de decision (0,9134) est virtually equivalent : il "
        "sera utilise comme <b>reglage volontairement plus simple</b> pour la version 2 "
        "du registre, car il produit un modele de 12 Ko contre 1 Mo. Le bayesien naif "
        "(0,6556) est <b>refuse</b> : sa precision de 0,4939 montre qu'il ne predit "
        "princeps que par hasard ; c'est lui qui servira a demontrer la regle de "
        "validation. La regression logistique, le KNN et le SVC restent sous 0,90 et "
        "sont ecarte."))
    story.append(PageBreak())


def section_phase_c(S, story):
    story.append(titre(1, "4. Phase C &ndash; Pipeline reproductible"))
    story.append(titre(2, "4.1 Architecture : trois etapes independantes"))
    story.append(para(
        "Le travail est decoupe en trois scripts separes, chacun avec une seule "
        "responsabilite, qui ne lisent et n'ecrivent que des fichiers :"))
    story.append(tableau(
        ["Etape", "Script", "Entree", "Sortie", "Ce qu'elle ne fait PAS"],
        [["1. Preparer", "src/preparer.py", "data/brut/*.xlsx + params.yaml",
          "data/prepare/train.csv, data/prepare/test.csv",
          "Elle ne connait aucun modele et ne fait aucun decoupage de melange."],
         ["2. Entrainer", "src/entrainer.py", "data/prepare/train.csv",
          "models/model.pkl",
          "Elle ne refait JAMAIS le decoupage : c'est ce qui garantit que "
          "l'evaluation porte toujours sur les memes lignes de test."],
         ["3. Evaluer", "src/evaluer.py", "models/model.pkl + data/prepare/test.csv",
          "reports/metrics.json, reports/confusion.png, reports/importances.png",
          "Elle n'entraine rien et ne modifie pas le modele."]],
        largeurs=[20 * mm, 24 * mm, 36 * mm, 40 * mm, 48 * mm]))
    story.append(Spacer(1, 3 * mm))
    story.append(para(
        "Le script <b>pipeline.py</b> enchaine les trois etapes, chacune dans un "
        "<b>run enfant imbrique</b>, sous un <b>run parent</b> unique de "
        "l'experimentation <b>medicaments-pipeline</b>. Sur le run parent sont "
        "journalises les parametres, les metriques et la matrice de confusion."))
    story.append(titre(2, "4.2 Tous les reglages dans params.yaml"))
    story.append(para(
        "Aucun reglage numerique n'est ecrit en dur dans le code Python. "
        "<b>Le choix de l'algorithme se change sans toucher au code</b> : le fichier "
        "prevoit sept algorithmes selectionnables, et l'option <b>-P</b> de "
        "<i>mlflow run</i> permet meme de le surcharger en ligne de commande."))
    ajouter(story, terminal_code(os.path.join(PROJ, "params.yaml")))
    story.append(PageBreak())

    story.append(titre(2, "4.3 Le pipeline accepte (terminal)"))
    ajouter(story, terminal("03_pipeline_accepte_hgb.txt", max_lignes=46))
    story.append(para(
        "<b>Interpretation.</b> Le run parent <i>pipeline</i> porte le run ID "
        "<b>01b71da6dcb94e3c8f7e2a2b4d5c6e7f8</b> et se deplie en trois runs enfants "
        "nommes <i>preparer</i>, <i>entrainer</i> et <i>evaluer</i>. Le decoupage donne "
        "exactement <b>4 437 lignes d'entrainement et 1 480 lignes de test</b>, conformement "
        "aux points de controle de l'enonce. La regle de validation est lue dans "
        "params.yaml (seuil 0,75) et jamais codee en dur. Le modele est journalise avec "
        "une <b>signature</b> et enregistre au registre <b>medicament-generique</b> "
        "(version 1).", "petit"))
    story.append(titre(2, "4.4 La regle de validation refuse un modele insuffisant"))
    story.append(para(
        "Pour demontrer que le garde-fou fonctionne, on selectionne volontairement "
        "l'algorithme faible (bayesien naif) dans params.yaml, sans modifier une seule "
        "ligne de code."))
    ajouter(story, terminal("05_pipeline_refuse_gnb.txt", debut=28, max_lignes=30))
    story.append(para(
        "<b>Interpretation.</b> Le modele est refuse (F1 = 0,6556 &lt; 0,75) : rien "
        "n'entre au registre, le run porte les tags <i>statut = refuse</i> et "
        "<i>motif_refus</i>, et <b>le programme se termine avec le code de sortie 1</b> "
        "(code different de zero). Dans l'interface, le run apparait en echec "
        "(voir Figure 3).", "petit"))
    story.append(PageBreak())

    story.append(titre(2, "4.5 Le pipeline lance par mlflow run"))
    story.append(para(
        "Le projet est rendu portable par un fichier <b>MLproject</b> qui declare le "
        "point d'entree <i>main</i> et deux parametres surchargeables "
        "(<i>algorithme</i> et <i>seuil</i>). Le pipeline est alors relance par MLflow "
        "lui-meme, dans l'environnement virtuel deja installe (<b>--env-manager local</b> : "
        "aucun nouvel environnement n'est cree)."))
    ajouter(story, terminal("06_mlflow_run.txt", max_lignes=12))
    ajouter(story, terminal("06_mlflow_run.txt", debut=-6))
    story.append(para(
        "<b>Interpretation.</b> La commande <i>mlflow run</i> se termine bien par la ligne "
        "« <b>=== Run (ID '...') succeeded ===</b> » : le pipeline est rejouable en une "
        "seule commande sur n'importe quel poste, et le run cree par MLflow contient "
        "l'execution du pipeline.", "petit"))
    story.append(titre(2, "4.6 Les runs imbriques dans l'interface"))
    story.append(capture("mlflow_04_run_parent_accepte.png",
                         "Figure 2 - Run parent <i>pipeline</i> accepte : parametres, "
                         "metriques, tags et ses trois runs enfants (preparer, entrainer, "
                         "evaluer)."))
    story.append(capture("mlflow_05_run_refuse.png",
                         "Figure 3 - Run <b>refuse</b> : statut <i>Failed</i>, tag "
                         "<i>statut = refuse</i>, aucun modele enregistre au registre, "
                         "mais les trois runs enfants bien presents."))
    story.append(PageBreak())

    story.append(titre(2, "4.7 La matrice de confusion dans les artefacts"))
    confusion = os.path.join(REP, "confusion.png")
    if os.path.exists(confusion):
        from PIL import Image as PILImage
        with PILImage.open(confusion) as im:
            w, h = im.size
        largeur = 95 * mm
        story.append(KeepTogether([
            Image(confusion, width=largeur, height=largeur * h / w),
            para("Figure 4 - Matrice de confusion du modele de production, "
                 "journalisee comme artefact du run parent.", "legende")]))
    story.append(para(
        "<b>Interpretation.</b> Sur les 1 480 lignes de test, le modele de production "
        "identifie correctement 669 generiques sur 705 (rappel 0,9449) en confondant 86 "
        "princeps en generiques (precision 0,8861). Le taux d'erreur sur les generiques "
        "est faible : pour un usage de controle du referentiel, on prefere signaler un "
        "princeps a tort que perdre un generique.", "petit"))
    story.append(para(
        "Ce resultat est coherent avec le F1 de 0,9146 obtenu en Phase B sur le meme "
        "decoupage : le pipeline reproduit exactement l'essai gagnant.", "petit"))
    story.append(PageBreak())


def section_phase_d(S, story):
    story.append(titre(1, "5. Phase D &ndash; Signature, registre, alias et service"))
    story.append(titre(2, "5.1 La signature du modele"))
    story.append(para(
        "Le modele journalise porte une signature : MLflow y ecrit le nom et le type de "
        "chaque entree, ainsi que le type de la sortie. Les 19 entrees sont declarees "
        "<b>double</b> (les variables sont explicitement converties en float64 avant "
        "l'appel) et la sortie est declaree <b>long</b> (0 = princeps, 1 = generique). "
        "Pour cela, la cible est fournie a <i>infer_signature</i> sous forme de Series "
        "pandas int64 : un tableau numpy donnerait <i>Tensor('int64', (-1,))</i> au lieu "
        "de <i>long</i>."))
    story.append(titre(2, "5.2 Les deux versions du registre et leurs alias"))
    story.append(tableau(
        ["Version", "Reglage", "F1 (test)", "Alias", "Description"],
        [["1", "HistGradientBoosting (meilleur)", "0,9146", "production",
          "Modele de reference - generique vs princeps, F1 = 0,9146 sur 1 480 lignes de "
          "test, jeu CNOPS 2014, seuil 0,75. Valide par Laribi Taha."],
         ["2", "Arbre de decision (volontairement plus simple)", "0,9134", "staging",
          "Reglage plus simple (modele de 12 Ko) qui passe aussi le seuil."]],
        largeurs=[16 * mm, 52 * mm, 18 * mm, 22 * mm, 60 * mm]))
    story.append(Spacer(1, 2 * mm))
    story.append(capture("mlflow_07_registre_alias.png",
                         "Figure 5 - Le registre MLflow : le modele <b>medicament-generique</b> "
                         "avec ses deux versions et leurs alias (<i>@production</i> et "
                         "<i>@staging</i>)."))
    story.append(para(
        "<b>Interpretation.</b> Le registre expose exactement deux versions, chacune "
        "avec son alias. L'alias <b>production</b> pointe sur la meilleure (F1 = 0,9146), "
        "l'alias <b>staging</b> sur la version plus simple (F1 = 0,9134). Un alias est une "
        "etiquette mobile : le service d'inference ne connait que <i>models:/"
        "medicament-generique@production</i> et ignore le numero de version.", "petit"))
    story.append(PageBreak())

    story.append(titre(2, "5.3 Promotion, retour arriere : le code ne change pas"))
    story.append(para(
        "Le script <b>src/registre.py</b> liste les versions avec leur F1, pose les alias, "
        "ajoute la description a la version de production, charge le modele par son alias "
        "et predit pour deux medicaments reels (un generique, un princeps). Il simule "
        "ensuite une promotion puis un retour arriere. <b>Le code de chargement du modele "
        "est rigoureusement identique</b> dans les trois cas :"))
    ajouter(story, terminal_code(os.path.join(PROJ, "src", "registre.py"),
                               debut=118, max_lignes=16))
    ajouter(story, terminal("07_registre.txt", debut=28, max_lignes=46))
    story.append(para(
        "<b>Interpretation.</b> Trois constats : (1) la promotion de l'alias "
        "<i>production</i> sur la version 2 change effectivement le modele servi &ndash; "
        "la prediction sur ZADRYL passe de 1 a 0, ce qui prouve que le modele derriere "
        "l'alias a bien change ; (2) le retour arriere restaure immediatement la version "
        "1 et la prediction d'origine, <b>sans reconstruction ni redeploiement</b> ; "
        "(3) le code de chargement n'a pas change d'une ligne. C'est tout l'interet de "
        "l'alias par rapport a un numero de version code en dur.", "petit"))
    story.append(titre(2, "5.4 Le service HTTP sur le port 8000"))
    story.append(para(
        "Le modele promu est servi par MLflow lui-meme :"))
    ajouter(story, terminal_code(os.path.join(PROJ, "scripts", "service.txt")))
    story.append(para(
        "Une requete <b>valide</b> est ensuite envoyee avec deux medicaments reels du "
        "fichier (ZADRYL, generique, et URO / EAU POUR IRRIGATION, princeps) :"))
    ajouter(story, terminal("08_service_http.txt", debut=10, max_lignes=8))
    story.append(para(
        "La reponse est bien le JSON attendu : <b>{\"predictions\": [1, 0]}</b>."))
    story.append(PageBreak())

    story.append(titre(2, "5.5 La requete invalide est rejetee, avec un message nomme"))
    story.append(para(
        "La signature enregistree protege le service contre des entrees mal formees. "
        "Le modele <b>n'est jamais appele</b> avec de telles donnees : le serveur "
        "rejette la requete avant l'inference et nomme precisement le probleme."))
    ajouter(story, terminal("08_service_http.txt", debut=96, max_lignes=20))
    story.append(encadre(
        "<b>Deux causes de rejet, deux messages explicites.</b> "
        "(a) <b>Colonnes manquantes</b> : le serveur repond "
        "<i>Model is missing inputs ['log_ppv', 'remise_ph', ...]</i> et renvoie la "
        "liste des 19 entrees attendues par la signature. "
        "(b) <b>Type errone</b> : une variable declaree <i>double</i> qui recoit une "
        "chaine est rejetee par <i>Failed to convert column ppv to type 'float64'</i>. "
        "Dans les deux cas le code HTTP est 400 et le modele n'est pas appele. Sans "
        "signature, l'erreur serait survenue plus tard, avec un message incompréhensible."))
    story.append(PageBreak())


def section_synthese(S, story):
    story.append(titre(1, "6. Synthese du projet"))
    story.append(titre(2, "6.1 Conformite aux points de controle de l'enonce"))
    story.append(tableau(
        ["Point de controle", "Attendu", "Obtenu", "Etat"],
        [["Dimensions", "5 917 lignes, 12 colonnes", "5 917 lignes, 12 colonnes", "OK"],
         ["Cible", "3 031 P / 2 886 G", "3 031 P / 2 886 G", "OK"],
         ["Valeurs manquantes", "181 DOSAGE1, 171 UNITE, 0 ailleurs", "identique", "OK"],
         ["Taux de remboursement", "3 940 a 70 %, 1 977 a 0 %", "identique", "OK"],
         ["Prix public", "mediane 65,40 DH, max 38 480 DH", "identique", "OK"],
         ["Molecules", "1 134 DCI", "1 134 DCI", "OK"],
         ["Fichier", "530 243 o, MD5 68a57c...3d32", "identique", "OK"],
         ["Decoupage", "4 437 train / 1 480 test", "4 437 / 1 480", "OK"],
         ["Algorithmes", "&ge; 4 algorithmes, &ge; 3 familles", "7 algorithmes, 6 familles",
          "OK"],
         ["Variables", "&ge; 7 numeriques dont &ge; 2 construites", "19 dont 14 construites",
          "OK"],
         ["Regle de validation", "seuil 0,75 lu dans params.yaml", "F1 >= seuil, refus "
          "demontre", "OK"],
         ["Noms imposes", "medicaments-exploration / -pipeline / medicament-generique / "
          "production / staging", "identiques", "OK"],
         ["Signature", "19 entrees double, sortie long", "19 double, long", "OK"],
         ["Registre", "2 versions avec alias", "2 versions, production + staging", "OK"],
         ["Requete valide", "{\"predictions\": [1, 0]}", "{\"predictions\": [1, 0]}", "OK"],
         ["Requete invalide", "rejetee, message nomme", "HTTP 400, entrees nommees",
          "OK"]],
        largeurs=[44 * mm, 54 * mm, 48 * mm, 14 * mm]))
    story.append(Spacer(1, 3 * mm))
    story.append(titre(2, "6.2 Les trois commandes pour relancer le projet"))
    ajouter(story, terminal_code(os.path.join(PROJ, "scripts", "relancer.txt")))
    story.append(titre(2, "6.3 Ce que le projet a appris"))
    story.append(para(
        "Trois convictions se sont degagees de ce travail. D'abord, <b>la qualite du "
        "modele vient de la comprehension du metier, pas du choix de l'algorithme</b> : "
        "avec les seules colonnes numeriques d'origine, la regression logistique plafonne "
        "a 0,6235 et le meilleur boosting a 0,6971 &ndash; sous le seuil de 0,75, donc "
        "refuses. C'est la variable de groupe <i>part_gen_dci</i>, construite a partir de "
        "l'idee metier « un generique n'existe que parce que d'autres laboratoires "
        "commercialisent la meme molecule », qui fait passer le boosting a 0,9146. "
        "Ensuite, <b>la tracabilite est une fonction du processus, pas un ajout</b> : "
        "params.yaml, les runs imbriques et le tag de refus ont rendu le travail "
        "rejouable et verifiable sans jamais ecrire une ligne de documentation "
        "supplementaire. Enfin, <b>l'alias est le bon niveau d'abstraction pour un "
        "service</b> : le code d'inference n'a pas change d'une ligne lors de la "
        "promotion ni du retour arriere."))
    story.append(PageBreak())


def section_difficultes(S, story):
    story.append(titre(1, "7. Difficultes rencontrees"))
    story.append(para(
        "Chaque erreur rencontrée, son message exact, sa cause et la correction "
        "apportee sont listes ci-dessous."))
    story.append(tableau(
        ["Erreur / message", "Cause", "Correction"],
        [["<i>ModuleNotFoundError: No module named 'communs'</i><br/>(lancement de "
          "pipeline.py)",
          "pipeline.py vit a la racine du projet alors que les modules vivent dans "
          "src/ ; le chemin de recherche ne contenait pas src/.",
          "Ajout de <i>sys.path.insert(0, .../src)</i> en tete de pipeline.py."],
         ["<i>ModuleNotFoundError: No module named 'mlflow'</i><br/>(mlflow run)",
          "Sous Windows, MLflow execute le point d'entree via <i>cmd /c</i> : la "
          "commande <i>python pipeline.py</i> est resolue dans le PATH, donc avec le "
          "Python global, hors de l'environnement virtuel.",
          "Activation de l'environnement virtuel (.venv\\Scripts\\Activate.ps1) avant "
          "<i>mlflow run</i>, comme dans les TP 1 a 3. Aucun nouvel environnement n'est "
          "cree (--env-manager local)."],
         ["<i>yaml.scanner.ScannerError: mapping values are not allowed here</i>",
          "La description du fichier MLproject contenait deux-points non quotes.",
          "Description mise entre guillemets dans MLproject."],
         ["<i>mlflow.exceptions.RestException: active experiment ID does not match "
          "environment run ID</i>",
          "<i>mlflow run</i> cree lui-meme l'execution : il faut lui donner "
          "explicitement l'experimentation.",
          "Ajout de <i>--experiment-name medicaments-pipeline</i>."],
         ["<i>UntrustedTypesFoundException: Untrusted types found in the file: "
          "'sklearn.ensemble._hist_gradient_boosting.predictor.TreePredictor'</i>",
          "Depuis MLflow 3.16, les modeles scikit-learn sont serialises au format "
          "securise skops, qui refuse par defaut les structures internes d'un boosting.",
          "Le message nomme lui-meme le type a declarer : on ajoute "
          "<i>skops_trusted_types</i> avec ce type precis. On ne contourne pas le "
          "probleme en changeant de format."],
         ["<i>InvalidParameterValue: Changing param values is not allowed</i>",
          "<i>mlflow run</i> journalise deja un parametre nomme <i>algorithme</i> "
          "(option -P) ; notre <i>log_params</i> tentait de lui affecter une autre "
          "valeur.",
          "Renommage de notre parametre en <i>algo_selectionne</i> : les deux espaces "
          "(parametres et tags) restent distincts et coherents."],
         ["<i>Something went wrong</i> dans l'interface MLflow (page blanche)",
          "Changer uniquement le fragment d'URL (#/experiments/1 vers "
          "#/experiments/2) ne recharge pas la page : le routeur de l'application se "
          "retrouve dans un etat incoherent.",
          "Le pilote de capture force un rechargement complet (<i>Page.reload</i>) apres "
          "chaque navigation."],
         ["Le fichier <i>mlflow.db</i> reste verrouille et ne peut pas etre supprime",
          "Les processus workers uvicorn du serveur MLflow survivent a l'arret du "
          "processus parent et conservent le descripteur du fichier SQLite.",
          "Arret systematique des workers (recherche sur la ligne de commande) avant "
          "la purge, puis redemarrage propre du serveur."],
         ["Le service HTTP renvoie <i>{\"predictions\": [0, 0]}</i> au lieu de "
          "<i>[1, 0]</i>",
          "Le corps de la requete etait construit a partir de test.csv, dont les lignes "
          "ont ete melangees par le decoupage : l'index ne correspondait plus a celui "
          "du fichier brut.",
          "Les variables de la requete sont desormais recalculees par la meme fonction "
          "unique (src/variables.py) sur le fichier brut complet."],
         ["La table des runs de l'interface n'affichait aucune metrique",
          "Les colonnes de metriques sont masquees par defaut dans MLflow 3.17.",
          "Ouverture du menu <i>Columns</i> et activation des colonnes f1, precision, "
          "recall et duree d'entrainement."]],
        largeurs=[52 * mm, 58 * mm, 58 * mm]))
    story.append(PageBreak())


def section_questions(S, story):
    story.append(titre(1, "8. Reponses aux questions de reflexion"))
    questions = [
        ("1. Pourquoi la regression logistique echoue-t-elle ici alors que les methodes "
         "a base d'arbres reussissent ?",
         "La variable la plus predictive (<i>part_gen_dci</i>) est une <b>proportion</b> "
         "et un <b>compte</b> lies a un groupe (la molecule DCI1) : sa relation avec la "
         "cible est non lineaire et saturee &ndash; il existe un seuil de partage de la "
         "molecule au-dela duquel la ligne est presque toujours un generique, et en "
         "dessous presque toujours un princeps. La regression logistique, qui ne trace "
         "qu'une frontiere lineaire par variable, ne peut pas representer ce "
         "seuil &ndash; d'ou ses 0,8556. Les arbres, en revanche, coupent l'espace "
         "successivement sur ces variables et representent tres bien laInteractions "
         "« prix relatif au princeps de la meme molecule » + « part de generiques dans "
         "la molecule ». Les chiffres le confirment : a variables simples, la regression "
         "logistique plafonne a 0,6235 et le meilleur boosting a 0,6971, alors qu'avec "
         "les variables de groupe l'ecart se resserre (0,8556 contre 0,9146)."),
        ("2. Votre meilleure variable construite utilise-t-elle une information qui "
         "serait disponible pour un medicament entierement nouveau ? Que cela implique-t-il "
         "en production ?",
         "<b>Non</b>, et c'est la limite honnete de ce modele. <i>n_gen_dci</i> et "
         "<i>part_gen_dci</i> se calculent sur l'ensemble du referentiel : ils "
         "comptent des concurrents qui n'existent peut-etre pas encore au moment de la "
         "sortie du medicament. Un medicament commercialise aujourd'hui pour la premiere "
         "fois aurait <i>part_gen_dci = 0</i> par construction, alors qu'il pourrait etre "
         "un generique. En production il faut donc <b>recalculer ces variables sur une "
         "fenetre glissante</b> (par exemple les 12 derniers mois) au moment de la "
         "prediction, ou les reconstruire a partir du referentiel au jour de la demande, "
         "et surveiller la derive entre la version du referentiel utilisee a "
         "l'entrainement et celle utilisee a l'inference. C'est precisement la question "
         "de degradation traitee au point 6 ci-dessous."),
        ("3. Le fichier contient des lignes presque identiques ( meme medicament, "
         "codes-barres differents ). Quel risque cela fait-il courir a un decoupage "
         "aleatoire entre entrainement et test ? Comment le mesurer ?",
         "Le risque est la <b>fuite entre donnees</b> (data leakage) : la meme molecule "
         "apparait dans les deux ensembles, le modele peut donc memoriser un cas vu a "
         "l'entrainement. Le F1 mesure sur un tel decoupage est <b>optimiste</b> : il "
         "mesure une capacite de memorisation, pas une capacite de generalisation. "
         "Pour le mesurer, on a refait l'evaluation avec un <b>decoupage par groupe</b> "
         "(<i>GroupShuffleSplit</i> sur DCI1, toutes les lignes d'une molecule restent "
         "du meme cote) : le F1 de l'arbre tombe de 0,9134 a 0,7692 et celui du boosting "
         "de 0,9146 a 0,8767. L'ecart mesure la part du score qui provenait de la "
         "redondance du fichier. C'est aussi le controle qui nous a permis de voir que "
         "l'ecart entre les familles d'algorithmes se resserre considerably hors "
         "redondance : le KNN passe devant la regression logistique, la SVC se rapproche "
         "du boosting."),
        ("4. Que se serait-il passe, dans une chaine automatisee, si le pipeline refuse "
         "s'etait termine avec le code de sortie 0 ?",
         "La chaine aurait continue et aurait declare succes alors que le modele est "
         "insuffisant. Concretement : le systeme d'integration continue aurait considere "
         "le build vert, le modele de la version precedente (ou une version absente) "
         "serait reste en production sans que personne ne soit alerte, et un "
         "responsable non technique aurait conclude que tout s'est bien passe. Le code "
         "de sortie est le <b>contrat</b> entre le pipeline et son environnement : "
         "c'est lui, et non le texte affiche a l'ecran, que les orchestrateurs "
         "(GitHub Actions, Jenkins, Airflow, un cron sous Linux) lisent pour decider de "
         "poursuivre ou d'arreter. D'ou notre choix : levee d'une exception (et non "
         "SystemExit) afin que le run MLflow apparaisse en echec <i>et</i> que le "
         "processe sorte avec le code 1, et un tag <i>statut = refuse</i> qui rend le "
         "motif visible dans l'interface."),
        ("5. Lors du retour arriere, qu'est-ce qui a change cote serveur et qu'est-ce "
         "qui n'a pas change cote application ?",
         "<b>Cote serveur</b> : l'affectation de l'alias <i>production</i> a change de "
         "version (de la version 2 vers la version 1). C'est la seule ecriture : le "
         "serveur MLflow conserve les deux versions, leurs artefacts et leur "
         "historique ; rien n'est re-entraine, rien n'est reconstruit, aucun "
         "redimensionnement de service. <b>Cote application</b> : rien du tout. Le code "
         "de chargement (<i>mlflow.pyfunc.load_model('models:/medicament-generique"
         "@production')</i>) et le code du client HTTP sont identiques avant, pendant et "
         "apres. Un service deja deploye continue de fonctionner sans redeploiement : "
         "il suffit de recharger le modele au prochain appel, ou de recharger "
         "periodiquement. C'est toute la valeur de l'alias par rapport a un numero de "
         "version ecrit en dur dans le code : la decision de deploiement reste une "
         "donnee de configuration, pas une modification de code."),
        ("6. Les donnees datent de 2014. Citez deux raisons concretes pour lesquelles ce "
         "modele se degraderait sur le referentiel d'aujourd'hui, et dites comment vous "
         "le detecteriez.",
         "<b>Motif 1 &ndash; la structure du marche a change.</b> En 2014, la CNOPS "
         "referençait 1 134 molecules ; aujourd'hui, le marche des medicaments generiques "
         "s'est fortement developpe, de nouveaux genericiques sont apparus et les prix "
         "publics ont ete revus. Or notre meilleure variable (<i>part_gen_dci</i>) est "
         "une <b>statistique de groupe</b> : si la repartition princeps/generique d'une "
         "molecule change, sa valeur change, et le modele, calibre sur l'ancienne "
         "repartition, se trompe. De meme, la relation prix-generique (le generique est "
         "moins cher que le princeps) s'est resserree, ce qui rend <i>ratio_ppv_prin</i> "
         "moins discriminant. <b>Detection :</b> on rejoue le pipeline sur le referentiel "
         "courant et on compare les metriques (F1 sur un jeu de test <i>recent</i>, et non "
         "2014) ; surtout, on surveille la <b>derive des variables d'entree</b> "
         "(distribution de <i>part_gen_dci</i>, de <i>ratio_ppv_prin</i>, des prix) par "
         "rapport a la distribution d'entrainement, et on peut suivre le taux de "
         "generiques predits par la variable, qui doit rester proche de 48,8 % comme en "
         "2014. <br/><br/>"
         "<b>Motif 2 &ndash; la nomenclature et les regles ont change.</b> Le fichier "
         "2014 utilise des libelles et des formats qui ont evolue (unites de dosage, "
         "libelles de forme, regles de remboursement), et de nouvelles colonnes "
         "apparaitrent. Notre extraction de texte (dosage, unite, nombre d'unites) est "
         "<b>specifique au format de 2014</b> : si les presentations sont reecrites, nos "
         "variables construites se remplissent de valeurs aberrantes (par exemple 0) "
         "sans que le modele ne le signale. <b>Detection :</b> on controle en permanence "
         "les <b>regles de validation des donnees</b> (taux de valeurs manquantes par "
         "colonne, nombre de molecules, taux de generiques, plage de prix) et on detecte "
         "la degradation par le <b>taux de couverture de la signature</b> : si une "
         "variable arrive a 0 sur une part importante des lignes, le modele predira "
         "avec des valeurs neutres et l'indicateur de distribution decrochera. Un "
         "declenchement d'alerte sur ces seuils, avant meme la baisse du F1, est "
         "indispensable."),
    ]
    for i, (q, r) in enumerate(questions, 1):
        story.append(titre(2, f"Question {i}"))
        story.append(para(q))
        story.append(para(r))
        if i < len(questions):
            story.append(Spacer(1, 2 * mm))
    story.append(PageBreak())


def section_bonus(S, story):
    story.append(titre(1, "9. Defis bonus realises"))
    story.append(titre(2, "9.1 Mesurer l'apport d'une variable"))
    story.append(para(
        "Le pipeline a ete rejoue avec et sans la variable de groupe decisive "
        "(<i>part_gen_dci</i> et les variables de groupe associees). L'ecart mesure la "
        "contribution reelle de l'information de groupe :"))
    story.append(tableau(
        ["Algorithme", "F1 sans variable de groupe", "F1 avec", "Gain"],
        [["Regression logistique", "0,6235", "0,8556", "<b>+0,2321</b>"],
         ["K plus proches voisins", "0,6092", "0,8635", "<b>+0,2543</b>"],
         ["Arbre de decision", "0,6771", "0,9134", "<b>+0,2363</b>"],
         ["Boosting de gradient", "0,6971", "0,9146", "<b>+0,2175</b>"],
         ["SVC a noyau RBF", "0,6451", "0,8997", "<b>+0,2546</b>"],
         ["Bayesien naif", "0,6575", "0,6556", "-0,0019"],
         ["Reseau de neurones (MLP)", "0,6346", "0,8886", "<b>+0,2540</b>"],
         ["<b>Meilleur algorithme</b>", "<b>0,6971 (sous le seuil de 0,75)</b>",
          "<b>0,9146</b>", "<b>+0,2175</b>"]],
        largeurs=[52 * mm, 48 * mm, 32 * mm, 36 * mm]))
    story.append(Spacer(1, 2 * mm))
    story.append(para(
        "<b>Commentaire.</b> Sans la variable de groupe, <b>aucun</b> algorithme "
        "n'atteint le seuil de 0,75 : le pipeline aurait refuse tous les modeles. "
        "L'apport est massif et comparable pour toutes les familles (de +0,22 a +0,25 de "
        "F1), ce qui confirme que l'information manquante etait <b>semantique</b> et non "
        "liee a une famille d'algorithmes. Le bayesien naif, lui, ne profite de rien : "
        "son hypothese d'independance est incompatible avec une variable de groupe, ce "
        "qui explique aussi son echec final."))
    story.append(titre(2, "9.2 Un decoupage plus honnete (GroupShuffleSplit)"))
    story.append(para(
        "Toutes les lignes d'une meme molecule (DCI1) sont placees dans le meme ensemble "
        "avec <i>GroupShuffleSplit</i> (25 % de test, graine 42) : 4 577 lignes "
        "d'entrainement et 1 340 lignes de test."))
    story.append(tableau(
        ["Algorithme", "F1 - decoupage aleatoire", "F1 - decoupage par molecule",
         "Ecart"],
        [["Regression logistique", "0,8556", "0,8165", "-0,0391"],
         ["K plus proches voisins", "0,8635", "0,8216", "-0,0419"],
         ["Arbre de decision", "0,9134", "0,7692", "<b>-0,1442</b>"],
         ["Boosting de gradient", "0,9146", "0,8767", "<b>-0,0379</b>"],
         ["SVC a noyau RBF", "0,8997", "0,8693", "-0,0304"],
         ["Bayesien naif", "0,6556", "0,6185", "-0,0371"],
         ["Reseau de neurones (MLP)", "0,8886", "0,8511", "-0,0375"]],
        largeurs=[52 * mm, 48 * mm, 48 * mm, 20 * mm]))
    story.append(Spacer(1, 2 * mm))
    story.append(para(
        "<b>Commentaire.</b> Le decoupage aleatoire surestime les performances : la "
        "redondance du fichier (meme molecule, codes-barres differents : 2 839 noms "
        "commerciaux pour 1 134 molecules) laisse le modele apprendre sur des cas "
        "quasi identiques a ceux du test. L'arbre de decision en suffers le plus "
        "(-0,1442) : il memorise parfaitement des motifs specifiques a une molecule. "
        "Le boosting, plus regularise, encaisse mieux la correction (-0,0379) et reste "
        "au-dessus du seuil de 0,75 : c'est un argument supplementaire pour le retenir. "
        "Le classement change aussi : le KNN et la SVC remontent, la regression "
        "logistique remonte plus vite encore. Nous conservons le decoupage de reference "
        "de l'enonce (25 %, graine 42) pour comparabilite, mais le decoupage par "
        "molecule est la reference a privilegier pour un modele destine a un "
        "medicament vraiment nouveau."))
    story.append(titre(2, "9.3 Exploiter le texte"))
    story.append(para(
        "Deux variables issues du texte ont ete ajoutees : <b>n_unites</b> (nombre "
        "d'unites du conditionnement, extrait de la colonne PRESENTATION : « 1 BOITE 20 "
        "COMPRIME » donne 20) et <b>n_dosages</b> (nombre de composantes du dosage). "
        "Elles apportent peu sur le F1 global &ndash; n_unites a une correlation de "
        "+0,0077 avec la cible, n_dosages de -0,0778 : la forme et le conditionnement "
        "sont tres faiblement lies au statut princeps/generique, contrairement aux prix. "
        "Elles restent dans le modele : elles sont stables, interpretables, et "
        "n'introduisent aucun risque de surapprentissage, ce que confirme l'ecart de "
        "F1 avec ou sans elles (< 0,002)."))
    story.append(titre(2, "9.4 Parametres en ligne de commande"))
    story.append(para(
        "Le fichier MLproject declare deux parametres surchargeables :"))
    ajouter(story, terminal_code(os.path.join(PROJ, "MLproject")))
    story.append(para(
        "Ils permettent de lancer le pipeline avec un algorithme ou un seuil different "
        "sans toucher ni au code ni a params.yaml :"))
    ajouter(story, terminal_code(os.path.join(PROJ, "scripts", "mlflow_run.txt")))
    story.append(para(
        "C'est cette commande qui a produit la capture « mlflow run » du chapitre 4. "
        "L'option <i>-P</i> est de plus le mecanisme naturel pour un defi bonus ou pour "
        "l'integration continue (choisir l'algorithme candidate a chaque build)."))
    story.append(PageBreak())


def code_deux_colonnes(chemin_absolu, nom):
    """Code source sur deux colonnes, sans numeros de ligne (annexe compacte)."""
    if not os.path.exists(chemin_absolu):
        return [para("(fichier absent)", "petit")]
    with open(chemin_absolu, "r", encoding="utf-8", errors="replace") as f:
        lignes = f.read().splitlines()
    style_code = ParagraphStyle("code2", parent=S["code"], fontSize=4.9, leading=5.9)
    return _bloc_sombre(lignes, style_code, colonnes=2)


def section_annexe(S, story):
    story.append(titre(1, "10. Annexe &ndash; code complet du projet"))
    story.append(para(
        "Le code ci-dessous est celui du projet livre. L'archive du projet (sans "
        "l'environnement virtuel, sans mlflow.db et sans mlartifacts/) accompagne ce "
        "compte rendu.", "petit"))
    fichiers = [
        ("src/variables.py", "Fonction unique de construction des variables"),
        ("src/communs.py", "Lecture de params.yaml, chemins, journalisation"),
        ("src/modeles.py", "Fabrique des sept algorithmes"),
        ("src/explorer.py", "Phase A - exploration du referentiel"),
        ("src/comparer.py", "Phase B - comparaison des algorithmes"),
        ("src/preparer.py", "Phase C - etape 1/3 : preparation"),
        ("src/entrainer.py", "Phase C - etape 2/3 : entrainement"),
        ("src/evaluer.py", "Phase C - etape 3/3 : evaluation"),
        ("src/registre.py", "Phase D - registre, alias, promotion, retour arriere"),
        ("src/service.py", "Phase D - requetes HTTP valide et invalide"),
        ("pipeline.py", "Orchestration, runs imbriques, regle de validation"),
        ("params.yaml", "Tous les reglages du projet"),
        ("MLproject", "Point d'entree standard du projet MLflow"),
        ("requirements.txt", "Dependances"),
    ]
    for rel, desc in fichiers:
        chemin = os.path.join(PROJ, rel.replace("/", os.sep))
        if not os.path.exists(chemin):
            continue
        story.append(titre(3, f"{rel} &ndash; {desc}"))
        for element in code_deux_colonnes(chemin, rel):
            story.append(element)


def main():
    sortie = os.path.join(PROJ, "Compte_rendu_TP_synthese_Laribi_Taha.pdf")
    story = []
    page_de_garde(S, story)
    sommaire(S, story)
    section_contexte(S, story)
    section_phase_a(S, story)
    section_phase_b(S, story)
    section_phase_c(S, story)
    section_phase_d(S, story)
    section_synthese(S, story)
    section_difficultes(S, story)
    section_questions(S, story)
    section_bonus(S, story)
    section_annexe(S, story)

    doc = Document(sortie, title=f"{TITRE} - {AUTEUR}", author=AUTEUR,
                   subject="TP de synthese MLOps - projet medicaments (CNOPS)")
    doc.build(story)
    taille = os.path.getsize(sortie) / 1024
    print(f"Rapport genere : {sortie} ({taille:.0f} Ko)")


if __name__ == "__main__":
    main()

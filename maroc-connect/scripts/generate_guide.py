"""Guide pédagogique autonome, construit à partir des preuves locales de la release."""
from __future__ import annotations

import csv
import json
from pathlib import Path
from xml.sax.saxutils import escape

from reportlab.graphics.shapes import Drawing, Line, Polygon, Rect, String
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import (
    Image,
    PageBreak,
    Paragraph,
    Preformatted,
    SimpleDocTemplate,
    Spacer,
    Table,
    TableStyle,
)

ROOT = Path(__file__).resolve().parents[1]
OUT = ROOT / "output/pdf/Maroc_Connect_Guide_Simple.pdf"
OUT.parent.mkdir(parents=True, exist_ok=True)
NAVY = colors.HexColor("#142e38")
TEAL = colors.HexColor("#087f70")
MUTED = colors.HexColor("#60777c")
LIGHT = colors.HexColor("#edf5f1")
LINE = colors.HexColor("#dce6e2")
AMBER = colors.HexColor("#ad6f23")
PALE = colors.HexColor("#fff5e7")
WIDTH, HEIGHT = A4
MARGIN = 46
CW = WIDTH - 2 * MARGIN
TOTAL_PAGES = 12

for name, filename in [("Segoe", "segoeui.ttf"), ("SegoeBold", "segoeuib.ttf"), ("Code", "consola.ttf")]:
    pdfmetrics.registerFont(TTFont(name, f"C:/Windows/Fonts/{filename}"))
pdfmetrics.registerFontFamily("Segoe", normal="Segoe", bold="SegoeBold", italic="Segoe", boldItalic="SegoeBold")

styles = getSampleStyleSheet()
styles.add(ParagraphStyle(name="BodyGuide", fontName="Segoe", fontSize=10.5, leading=14.7,
                          textColor=NAVY, spaceAfter=8))
styles.add(ParagraphStyle(name="SmallGuide", parent=styles["BodyGuide"], fontSize=8.4, leading=11.8, textColor=MUTED, spaceAfter=7))
styles.add(ParagraphStyle(name="TitleGuide", fontName="SegoeBold", fontSize=25, leading=30, textColor=NAVY, spaceAfter=11))
styles.add(ParagraphStyle(name="SubGuide", fontName="SegoeBold", fontSize=13, leading=18, textColor=TEAL, spaceBefore=8, spaceAfter=7))
styles.add(ParagraphStyle(name="TableGuide", parent=styles["BodyGuide"], fontSize=9.3, leading=13, spaceAfter=0))
styles.add(ParagraphStyle(name="TableSmall", parent=styles["TableGuide"], fontSize=8.7, leading=12.1))
styles.add(ParagraphStyle(name="Eyebrow", fontName="SegoeBold", fontSize=9, leading=13, textColor=TEAL, spaceAfter=9))
styles.add(ParagraphStyle(name="Hero", fontName="SegoeBold", fontSize=35, leading=42, textColor=NAVY, spaceAfter=17))
styles.add(ParagraphStyle(name="CodeGuide", fontName="Code", fontSize=8.5, leading=12, textColor=NAVY,
                          backColor=LIGHT, borderPadding=11, spaceBefore=4, spaceAfter=13))
styles.add(ParagraphStyle(name="Stat", fontName="SegoeBold", fontSize=25, leading=31, textColor=TEAL, alignment=TA_CENTER))
styles.add(ParagraphStyle(name="StatLabel", parent=styles["TableGuide"], alignment=TA_CENTER, fontSize=9))


def clean(text):
    return str(text).replace("\u2013", "-").replace("\u2014", "-").replace("\u2011", "-")


def p(text, style="BodyGuide"):
    return Paragraph(clean(text), styles[style])


def number(value, decimals=0):
    return f"{value:,.{decimals}f}".replace(",", " ").replace(".", ",")


def read(name):
    return json.loads((ROOT / name).read_text(encoding="utf-8"))


def table(headers, rows, widths, small=False, highlight=None):
    style = "TableSmall" if small else "TableGuide"
    content = [[p(f"<b>{escape(str(h))}</b>", style) for h in headers]]
    content += [[p(str(cell), style) for cell in row] for row in rows]
    t = Table(content, colWidths=widths, hAlign="LEFT", repeatRows=1)
    commands = [
        ("BACKGROUND", (0, 0), (-1, 0), LIGHT),
        ("VALIGN", (0, 0), (-1, -1), "TOP"),
        ("LEFTPADDING", (0, 0), (-1, -1), 10), ("RIGHTPADDING", (0, 0), (-1, -1), 10),
        ("TOPPADDING", (0, 0), (-1, -1), 7), ("BOTTOMPADDING", (0, 0), (-1, -1), 7),
        ("LINEBELOW", (0, 0), (-1, 0), .7, LINE),
        ("LINEBELOW", (0, 1), (-1, -1), .4, LINE),
    ]
    if highlight is not None:
        commands += [("BACKGROUND", (0, highlight + 1), (-1, highlight + 1), LIGHT)]
    t.setStyle(TableStyle(commands))
    return t


def note(title, text, amber=False):
    t = Table([[p(f"<b>{title}</b><br/>{text}")]], colWidths=[CW])
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), PALE if amber else LIGHT),
        ("BOX", (0, 0), (-1, -1), .6, colors.HexColor("#e7d5b6") if amber else LINE),
        ("LEFTPADDING", (0, 0), (-1, -1), 13), ("RIGHTPADDING", (0, 0), (-1, -1), 13),
        ("TOPPADDING", (0, 0), (-1, -1), 11), ("BOTTOMPADDING", (0, 0), (-1, -1), 4)]))
    return t


def stats(items):
    cells = [[p(value, "Stat"), p(label, "StatLabel")] for value, label in items]
    inner = []
    for cell in cells:
        block = Table([[cell[0]], [cell[1]]], colWidths=[CW / len(cells) - 10])
        block.setStyle(TableStyle([("TOPPADDING", (0, 0), (-1, -1), 1), ("BOTTOMPADDING", (0, 0), (-1, -1), 3)]))
        inner.append(block)
    t = Table([inner], colWidths=[CW / len(cells)] * len(cells))
    t.setStyle(TableStyle([("BACKGROUND", (0, 0), (-1, -1), LIGHT), ("TOPPADDING", (0, 0), (-1, -1), 12),
                          ("BOTTOMPADDING", (0, 0), (-1, -1), 10)]))
    return t


def box(draw, x, y, w, h, title, lines, fill=LIGHT):
    draw.add(Rect(x, y, w, h, rx=7, ry=7, fillColor=fill, strokeColor=LINE, strokeWidth=.6))
    draw.add(String(x + 12, y + h - 23, title, fontName="SegoeBold", fontSize=10.5, fillColor=TEAL))
    for i, line in enumerate(lines):
        draw.add(String(x + 12, y + h - 42 - 15 * i, line, fontName="Segoe", fontSize=9, fillColor=NAVY))


def arrow(draw, x1, y1, x2, y2):
    draw.add(Line(x1, y1, x2, y2, strokeColor=TEAL, strokeWidth=1.4))
    if y1 == y2:
        draw.add(Polygon([x2, y2, x2 - 5, y2 + 3, x2 - 5, y2 - 3], fillColor=TEAL, strokeColor=TEAL))
    else:
        draw.add(Polygon([x2, y2, x2 - 3, y2 + 5, x2 + 3, y2 + 5], fillColor=TEAL, strokeColor=TEAL))


def pipeline_diagram():
    d = Drawing(CW, 232)
    w = (CW - 28) / 2
    boxes = [(0, 154, "1. Source ANRT", ["Télécharger le classeur.", "Vérifier sa provenance."]),
             (w + 28, 154, "2. Préparation", ["Contrôler dates et unités.", "Construire la série propre."]),
             (w + 28, 57, "3. Comparaison", ["Entraîner sur le passé.", "Choisir sur la validation."]),
             (0, 57, "4. Évaluation", ["Tester le candidat retenu.", "Accepter ou refuser."])]
    for x, y, title, lines in boxes:
        box(d, x, y, w, 76, title, lines)
    arrow(d, w, 192, w + 25, 192)
    arrow(d, w + 28 + w / 2, 154, w + 28 + w / 2, 136)
    # La flèche de comparaison vers évaluation pointe vers la gauche.
    d.add(Line(w + 28, 95, w + 3, 95, strokeColor=TEAL, strokeWidth=1.4))
    d.add(Polygon([w + 3, 95, w + 8, 98, w + 8, 92], fillColor=TEAL, strokeColor=TEAL))
    d.add(String(0, 27, "DVC décrit ces étapes. Prefect les orchestre. MLflow conserve les expériences.",
                 fontName="Segoe", fontSize=9, fillColor=MUTED))
    return d


def split_diagram():
    d = Drawing(CW, 108)
    w = (CW - 22) / 3
    box(d, 0, 17, w, 85, "PASSÉ INITIAL", ["63 trimestres", "2006Q1 à 2021Q3"])
    box(d, w + 11, 17, w, 85, "VALIDATION", ["12 prévisions", "2021Q4 à 2024Q3"])
    box(d, 2 * w + 22, 17, w, 85, "TEST FINAL", ["8 prévisions", "2024Q4 à 2026Q3"], PALE)
    d.add(String(0, 1, "Schéma non proportionnel. Le passé s'allonge à chaque nouvelle prévision.", fontName="Segoe", fontSize=8, fillColor=MUTED))
    return d


def architecture_diagram():
    d = Drawing(CW, 248)
    w = (CW - 20) / 2
    box(d, 0, 143, w, 100, "SUR LE POSTE PYTHON", ["Entraînement et DVC", "MLflow : suivi et registre", "Prefect : orchestration"])
    box(d, w + 20, 143, w, 100, "DANS DOCKER COMPOSE", ["Django + API FastAPI", "Redis : quota partagé", "Node-RED : déclenchement"])
    box(d, 0, 14, CW, 98, "DÉMONSTRATION KUBERNETES DISTINCTE", ["La même image de l'API, sur 3 réplicas, avec Redis.",
        "Accès local par un tunnel sur le port 8080.", "Le tableau de bord reste dans Compose dans cette version."])
    arrow(d, w / 2, 143, w / 2, 115)
    d.add(String(w / 2 + 9, 123, "image versionnée", fontName="Segoe", fontSize=8.3, fillColor=MUTED))
    return d


def comparison_chart(results):
    labels = {"naive": "Dernière valeur", "drift": "Tendance moyenne", "seasonal": "Référence saisonnière",
              "ridge_1": "Ridge - pénalité 1", "ridge_100": "Ridge - pénalité 100", "ridge_10000": "Ridge - pénalité 10 000",
              "forest": "Forêt", "boosting": "Boosting"}
    ordered = sorted(results, key=lambda name: results[name]["mae"])
    d = Drawing(CW, 218)
    left, bar_width, top, step = 155, CW - 218, 201, 24
    max_value = max(results[k]["mae"] for k in ordered)
    for i, key in enumerate(ordered):
        y = top - i * step
        value = results[key]["mae"]
        d.add(String(0, y + 2, labels[key], fontName="SegoeBold" if key == "seasonal" else "Segoe", fontSize=9, fillColor=NAVY))
        d.add(Rect(left, y - 2, bar_width * value / max_value, 12,
                   fillColor=TEAL if key == "seasonal" else colors.HexColor("#adcbc0"), strokeColor=None))
        d.add(String(CW - 6, y, number(value / 1000), textAnchor="end", fontName="SegoeBold", fontSize=9, fillColor=NAVY))
    d.add(String(0, 2, "MAE de validation, en milliers d'abonnements. Plus petit = meilleur.", fontName="Segoe", fontSize=8.5, fillColor=MUTED))
    return d


class GuideDoc(SimpleDocTemplate):
    def afterFlowable(self, flowable):
        if getattr(flowable, "bookmark", None):
            self.canv.bookmarkPage(flowable.bookmark)
            self.canv.addOutlineEntry(flowable.getPlainText(), flowable.bookmark, level=0)


def page_frame(canvas, doc):
    canvas.saveState()
    canvas.setTitle("Maroc Connect - Comprendre le projet et le travail réalisé")
    canvas.setAuthor("Projet Laribi Taha - guide pédagogique")
    canvas.setSubject("Guide du projet MLOps Maroc Connect, état de la version locale v0.1.0")
    canvas.setStrokeColor(LINE)
    canvas.line(MARGIN, HEIGHT - 40, WIDTH - MARGIN, HEIGHT - 40)
    canvas.setFont("SegoeBold", 9)
    canvas.setFillColor(TEAL)
    canvas.drawString(MARGIN, HEIGHT - 29, "maroc connect.")
    canvas.setFont("Segoe", 8)
    canvas.setFillColor(MUTED)
    canvas.drawRightString(WIDTH - MARGIN, HEIGHT - 29, "GUIDE PRATIQUE  /  v0.1.0")
    canvas.line(MARGIN, 37, WIDTH - MARGIN, 37)
    canvas.setFont("Segoe", 7.8)
    canvas.drawString(MARGIN, 23, "État documenté au 7 décembre 2026 - démonstration locale")
    canvas.drawRightString(WIDTH - MARGIN, 23, f"{doc.page} / {TOTAL_PAGES}")
    canvas.restoreState()


story = []


def page(n, title, question):
    if story:
        story.append(PageBreak())
    story.append(p(f"{n:02d}  /  COMPRENDRE MAROC CONNECT", "Eyebrow"))
    heading = p(title, "TitleGuide")
    heading.bookmark = f"section-{n}"
    story.extend([heading, p(question), Spacer(1, 6)])


def sub(title, text=None):
    story.append(p(title, "SubGuide"))
    if text:
        story.append(p(text))


def bullet(text):
    story.append(p("<b>•</b>  " + text))


def source(text):
    story.extend([Spacer(1, 6), p("<b>Pour vérifier :</b> " + text, "SmallGuide")])


def code(text):
    story.append(Preformatted(clean(text), styles["CodeGuide"]))


audit = read("reports/data-audit.json")
selection = read("reports/selection.json")
evaluation = read("reports/evaluation.json")
status = read("reports/validation-status.json")
explanation = read("reports/explain/explanations.json")
forecast = explanation["forecast"]
with (ROOT / "data/processed/series.csv").open(encoding="utf-8", newline="") as stream:
    history = list(csv.DictReader(stream))

# 1 - Lecture rapide et plan.
story.extend([Spacer(1, 20), p("PROJET MLOPS  /  LARIBI TAHA", "Eyebrow"),
    p("Maroc Connect<br/>Comprendre le projet,<br/>simplement.", "Hero"),
    p("Ce guide explique ce qui a été construit, comment les outils travaillent ensemble et comment utiliser la première version locale."),
    Spacer(1, 13), stats([("83", "trimestres ANRT"), ("15", "tests réussis"), ("3", "réplicas de l'API")]), Spacer(1, 20),
    note("L'idée en une phrase", "Prévoir le parc Internet marocain du prochain trimestre, puis rendre cette prévision reproductible, accessible et maintenable."),
    Spacer(1, 16)])
story.append(table(["Comprendre", "Passer à l'action"], [
    ["2. Les données et la question métier", "7. Docker, Kubernetes et l'application"],
    ["3. Comment on entraîne sans tricher", "8. Sécurité et vérifications réalisées"],
    ["4. Les modèles comparés", "9. Le lien avec les onze TP"],
    ["5. Le résultat et son explication", "10. Ouvrir et utiliser les services"],
    ["6. À quoi sert chaque outil", "11-12. Réentraîner, limites et suite"],
], [CW / 2, CW / 2]))
story.extend([Spacer(1, 16), p("<b>À retenir dès le départ :</b> les modèles IA ont bien été entraînés. Le service utilise actuellement une règle saisonnière parce qu'elle a gagné la comparaison de validation. Le projet MLOps reste complet dans son parcours local, même si le meilleur prédicteur est simple."),
              p("Les résultats décrivent les exécutions conservées le 7 décembre 2026. Une application locale reste accessible seulement si ses services sont démarrés.", "SmallGuide")])

# 2 - Données.
page(2, "Que veut-on prévoir ?", "La question est précise : combien d'abonnements Internet le Maroc comptera-t-il à la fin du prochain trimestre ?")
sub("Une donnée réelle, une cible claire", "La source est le jeu <b>« Parc de l'Internet » de l'ANRT</b>, disponible sur data.gov.ma sous licence ODbL. Il contient plusieurs indicateurs ; la première version utilise seulement le parc global, identifié par la colonne Q.")
story.append(table(["Propriété", "Valeur vérifiée"], [
    ["Période", "2006Q1 à 2026Q3, soit 83 trimestres consécutifs"],
    ["Cible", "Nombre d'abonnements Internet, toutes offres confondues"],
    ["Unité d'origine", "Milliers d'abonnements : une valeur de 44 306 devient 44 306 000"],
    ["Contrôles", "Aucune cible manquante, aucun trimestre dupliqué et aucun trou dans la série"],
], [125, CW - 125]))
story.extend([Spacer(1, 13), Image(str(ROOT / "reports/explain/history.png"), width=CW, height=CW * 640 / 1600),
    p("Historique effectivement utilisé. La hausse de long terme n'empêche pas des baisses d'un trimestre à l'autre.", "SmallGuide"),
    note("Deux précautions importantes", "Un abonnement n'est pas une personne unique. De plus, toutes les colonnes n'ont pas la même unité : la fibre FTTH n'est pas ajoutée automatiquement au parc global."),
    Spacer(1, 10), p("Le fichier original et son empreinte SHA-256 sont conservés. Une empreinte est une signature du <i>contenu</i> : elle permet de repérer un changement de fichier, mais ne prouve pas à elle seule qui l'a publié.")])
source("reports/data-audit.json et data/raw/source.json ; <link href='https://www.data.gov.ma/data/fr/dataset/parc-de-l-internet-2006-2022' color='#087f70'>fiche ANRT sur data.gov.ma</link>.")

# 3 - Protocole.
page(3, "Comment apprend-on sans tricher ?", "Pour prévoir demain, le modèle doit travailler uniquement avec ce qui était déjà connu auparavant.")
story.append(split_diagram())
sub("1. Construire des exemples à partir du passé", "Chaque exemple contient le dernier parc connu, les variations des quatre trimestres précédents, leur moyenne et la saison du trimestre à prévoir. La cible est le parc du trimestre suivant. Les modèles appris estiment une variation, ajoutée au dernier niveau connu.")
sub("2. Choisir sur la validation", "On compare les candidats sur douze prévisions historiques. Pour prévoir 2021Q4, on apprend jusqu'à 2021Q3. Pour prévoir 2022Q1, on ajoute 2021Q4 au passé, puis on réentraîne. Cette fenêtre qui s'allonge s'appelle <b>expanding-window</b>.")
story.append(table(["À chaque tour", "Exemple"], [
    ["Apprendre", "Utiliser seulement les observations jusqu'à 2021Q3"],
    ["Prévoir", "Estimer 2021Q4 sans regarder sa valeur réelle"],
    ["Mesurer et avancer", "Révéler 2021Q4, mesurer l'erreur et passer au trimestre suivant"],
], [123, CW - 123]))
sub("3. Évaluer le candidat retenu", "Les huit derniers trimestres servent au test final. On évalue le candidat sélectionné sur validation, puis on le réajuste sur les 83 observations pour produire la prochaine prévision. Au début de la validation, 63 points historiques donnent 58 exemples après création des retards.")
story.append(note("Pourquoi aucun découpage aléatoire ?", "Un mélange aléatoire pourrait utiliser des informations plus récentes pour juger une prévision plus ancienne. Le test final a désormais été consulté : les prochains choix doivent s'appuyer sur la validation et sur de nouvelles publications, sans optimiser continuellement sur ces huit résultats.", amber=True))
source("src/maroc_connect/model.py, training.py ; tests/test_data_model.py.")

# 4 - Modèles.
page(4, "Quels modèles ont été comparés ?", "La complexité est utile seulement si elle améliore les résultats. Les références simples servent de point de comparaison.")
story.append(comparison_chart(selection["validation"]))
sub("Lire le graphique", "La <b>MAE</b> est l'erreur absolue moyenne. Une prévision de 42 millions face à une réalité de 43 millions produit une erreur absolue de 1 million. On calcule cette erreur pour chaque période, puis sa moyenne. Plus la MAE est petite, mieux c'est.")
story.append(table(["Famille", "Principe"], [
    ["Références", "Dernière valeur connue, tendance moyenne ou croissance du même trimestre un an plus tôt"],
    ["Ridge", "Régression linéaire régularisée : on limite les coefficients trop importants. Trois pénalités sont testées."],
    ["Forêt / boosting", "Plusieurs arbres combinés pour apprendre des relations moins linéaires, avec un budget limité"],
], [119, CW - 119]))
sub("Et l'AutoML ?", "FLAML et H2O explorent automatiquement plusieurs configurations ; Orange permet une comparaison visuelle. Ces expériences ont aussi été exécutées, mais selon un protocole <b>à origine fixe</b>, distinct du classement principal ci-dessus.")
story.append(p("Sur cette comparaison séparée : FLAML ≈ 596 000, Orange ≈ 603 000 et H2O ≈ 662 000 abonnements d'erreur moyenne de validation. Ces valeurs ne doivent pas être mélangées directement avec le classement expanding-window.", "SmallGuide"))
source("reports/selection.json ; benchmark-flaml.json, benchmark-orange.json et benchmark-h2o.json.")

# 5 - Résultats.
page(5, "Quel est le résultat actuel ?", "Le champion est la référence saisonnière. C'est une règle explicite, pas un modèle IA appris.")
story.append(stats([("42,362 M", "prévision de 2026Q4"), ("352 000", "MAE sur le test final"), ("75,1 %", "gain face à la dernière valeur")]))
sub("Le calcul peut se refaire à la main")
story.append(note("Même trimestre de l'année précédente", "Dernier parc connu : <b>44 306 000</b> (2026Q3).<br/>Croissance de 2025Q4 : 41 464 000 - 43 408 000 = <b>-1 944 000</b>.<br/>Prévision de 2026Q4 : 44 306 000 - 1 944 000 = <b>42 362 000</b>."))
sub("Ce que montrent les huit trimestres de test")
story.append(table(["Mesure", "Valeur", "Sens"], [
    ["MAE du champion", number(evaluation["test"]["mae"]), "Écart moyen, en abonnements"],
    ["MAE dernière valeur", number(evaluation["naive_test"]["mae"]), "Référence comparée sur les mêmes périodes"],
    ["RMSE du champion", number(evaluation["test"]["rmse"]), "Pénalise davantage les grosses erreurs"],
    ["MASE du champion", number(evaluation["test"]["mase"], 3), "Erreur rapportée aux variations naïves du passé"],
], [139, 99, CW - 238]))
sub("Prévision et incertitude", "La bande affichée va de <b>41 821 000 à 42 903 000</b> abonnements. Elle reprend un quantile des erreurs de validation. Elle est indicative : ce n'est pas une garantie de couverture de 80 % pour le futur.")
story.append(note("Ce résultat ne signifie pas « 75 % de précision »", "Le gain de 75,1 % est une réduction de MAE face à une référence précise, sur huit trimestres. La réalité de 2026Q4 n'était pas disponible dans la source acquise : cette prévision reste à confronter à sa publication.", amber=True))
source("reports/evaluation.json, docs/MODEL_CARD.md et reports/explain/explanations.json.")

# 6 - Outils.
page(6, "Pourquoi autant d'outils ?", "Chaque outil répond à une question différente. Ils forment une chaîne, plutôt qu'une collection de logiciels à lancer sans but.")
story.append(table(["Outil", "Question à laquelle il répond", "Image simple"], [
    ["Git", "Quel code et quelle configuration ont été utilisés ?", "Le carnet des versions du code"],
    ["DVC", "Quelles données et quels résultats faut-il restaurer ou recalculer ?", "La bibliothèque des données et du pipeline"],
    ["MLflow", "Quels essais ont été faits, avec quels scores et quel artefact ?", "Le journal des expériences et le registre"],
    ["Prefect", "Quand lancer les étapes, comment les observer et relancer un échec ?", "Le chef d'orchestre"],
    ["Node-RED", "Comment demander une exécution ou surveiller le service visuellement ?", "Le bouton et les branchements"],
], [71, 268, CW - 339]))
story.extend([Spacer(1, 15), pipeline_diagram()])
sub("Le cache DVC évite le travail inutile", "DVC examine les données, le code et les paramètres. Si rien d'utile n'a changé, il réutilise les sorties disponibles. Une seconde exécution a effectivement indiqué que les étapes étaient à jour. <b>Demander le workflow ne force donc pas forcément un nouvel entraînement.</b>")
story.append(p("Une version exploitable relie ainsi : le code Git, l'empreinte du fichier ANRT, les paramètres, l'exécution MLflow et l'image déployée. Le registre possède notamment un alias <b>candidate</b> pour le candidat et <b>champion</b> pour la version retenue."))
source("dvc.yaml, dvc.lock, reports/dvc-cache-check.txt et reports/prefect-run.json.")

# 7 - Déploiement.
page(7, "De la prévision à l'application", "L'entraînement produit un artefact. L'application charge cet artefact pour répondre rapidement, sans réentraîner à chaque clic.")
story.append(architecture_diagram())
story.append(table(["Terme", "Explication concrète"], [
    ["API FastAPI", "Le guichet : reçoit une demande et renvoie une réponse JSON avec la prévision et sa version"],
    ["Docker", "L'emballage : contient l'application et ses dépendances dans une image reproductible"],
    ["Pod / réplica", "Une copie en fonctionnement de l'API dans Kubernetes"],
    ["Kubernetes", "Le gestionnaire : remplace une copie défaillante, répartit l'accès et organise les mises à jour"],
    ["Django / Expo", "Les interfaces : tableau de bord web avec historique et client mobile de démonstration"],
], [103, CW - 103]))
sub("Un clic, de bout en bout", "Le navigateur appelle Django. Django interroge l'API Docker avec une clé conservée côté serveur. L'API utilise le modèle déjà chargé et renvoie notamment la période prévue, le nombre d'abonnements et la version. Redis partage le compteur de quota entre copies de l'API.")
story.append(note("Ce qui a réellement été dimensionné", "L'API Kubernetes a été testée sur deux puis trois réplicas. Cette augmentation a été manuelle. L'autoscaling HPA, la réplication du site Django et une infrastructure publique ne sont pas validés dans cette version.", amber=True))
source("compose.yaml, deploy/k8s/api.yaml et reports/validation-status.json.")

# 8 - Vérifications.
page(8, "Qu'est-ce qui a été vérifié ?", "Une installation réussie ne suffit pas : il faut vérifier les réponses, les erreurs, la version chargée et le comportement pendant un incident.")
story.append(stats([("15 / 15", "tests automatisés"), ("240 / 240", "réponses readiness pendant incidents"), ("Identique", "prévision local / Docker / K8s")]))
sub("Tests du modèle et des artefacts")
bullet("Les données invalides, les doublons et les trous de dates sont refusés.")
bullet("Changer des valeurs futures ne modifie pas les prévisions antérieures.")
bullet("Un artefact modifié ou un chemin de chargement extérieur au dossier autorisé est refusé ; le retour à une version précédente est testé.")
sub("Contrat de l'API")
story.append(table(["Code HTTP", "Signification dans le projet"], [
    ["200", "La demande est valide et la réponse a été produite"],
    ["401", "Clé d'accès absente ou incorrecte"],
    ["409", "Période demandée incompatible avec l'historique du modèle chargé"],
    ["413 / 422", "Requête trop volumineuse / contenu invalide"],
    ["429", "Quota de requêtes dépassé"],
], [90, CW - 90]))
sub("Tests de déploiement", "Des requêtes réelles ont été envoyées à Docker et Kubernetes, y compris avec quatre appels concurrents. Le test interne de résilience a supprimé un pod, déclenché une mise à jour puis un rollback : ses 240 requêtes <b>readiness</b> ont réussi. Cela ne constitue pas un SLA public ni 240 tests métier distincts.")
story.append(p("La clé n'est pas intégrée à l'image ; le processus API tourne sans privilèges root. Les empreintes vérifient l'intégrité, pas l'identité d'un auteur. HTTPS public et authentification individuelle restent à mettre en place avant une ouverture à des utilisateurs externes.", "SmallGuide"))
source("reports/junit.xml, k8s-resilience.json, smoke-docker.json, smoke-k8s.json et validation-status.json.")

# 9 - Couverture.
page(9, "Le lien avec les onze TP", "Voici ce qui a été repris, avec une distinction explicite entre exécution réelle et préparation.")
story.append(table(["TP", "Application dans Maroc Connect", "État"], [
    ["1", "Environnement isolé, Git, versions des dépendances", "Mis en place"],
    ["2", "Préparer, sélectionner, évaluer ; paramètres séparés", "Exécuté"],
    ["3", "Runs MLflow, signatures, registre et alias", "Exécuté"],
    ["4", "DVC : données, pipeline, cache, stockage local", "Exécuté"],
    ["5", "FLAML et Orange ; exports et parcours KNIME", "KNIME à valider"],
    ["6", "H2O AutoML, classement, export binaire", "Exécuté"],
    ["7", "Prefect ; bouton Node-RED jusqu'au workflow terminé", "Exécuté"],
    ["8", "SHAP, LIME, PDP, permutation et candidat EBM", "Parcours adapté"],
    ["9", "Docker, K8s, réplicas, remplacement, rollout, rollback", "Testé en local"],
    ["10", "FastAPI, schémas, clé, quotas et tests HTTP", "Testé en local"],
    ["11", "Django testé ; Expo compilé ; prototype Flask préparé", "Téléphone à tester"],
], [32, 350, CW - 382], small=True))
sub("Les concepts changent avec le problème", "Les TP bancaires faisaient de la classification : fraude ou non. Ici, on prévoit un nombre. F1 et ROC-AUC sont donc remplacés par MAE, RMSE et MASE. Dans les outils low-code, la cible <b>growth</b> reste numérique.")
story.append(note("Explicabilité : rester cohérent avec le cas métier", "La règle saisonnière s'explique directement. Les méthodes XAI sont appliquées à un candidat appris séparé. Il n'y a pas de groupes protégés dans cette série nationale : une mesure d'équité individuelle serait artificielle. Aucune monotonie métier n'est imposée sans justification ; modifier le passé n'est pas un contrefactuel actionnable."))
story.extend([Spacer(1, 9), p("Les courbes ICE et un workflow KNIME exécuté ne sont pas validés ici. H2O est épinglé en version libre 3.46.0.12 : son export binaire a été réalisé, son export MOJO n'est pas disponible dans cette variante.", "SmallGuide")])
source("docs/TP-COVERAGE.md et reports/explain-candidate/explanations.json.")

# 10 - Utilisation.
page(10, "Comment utiliser le projet au quotidien", "Les commandes ci-dessous se lancent dans PowerShell, depuis le dossier maroc-connect. Docker Desktop doit être démarré pour les conteneurs.")
sub("Ouvrir les interfaces")
story.append(table(["Interface", "Adresse locale", "À regarder"], [
    ["Application", "<link href='http://127.0.0.1:8001' color='#087f70'>127.0.0.1:8001</link>", "Historique, prévision, erreur et version"],
    ["MLflow", "<link href='http://127.0.0.1:5000' color='#087f70'>127.0.0.1:5000</link>", "Expériences et registre"],
    ["Prefect", "<link href='http://127.0.0.1:4200' color='#087f70'>127.0.0.1:4200</link>", "Tâches, états et journaux"],
    ["Node-RED", "<link href='http://127.0.0.1:1880' color='#087f70'>127.0.0.1:1880</link>", "Flux de surveillance et bouton"],
    ["Aperçu Expo", "<link href='http://127.0.0.1:8082' color='#087f70'>127.0.0.1:8082</link>", "Client web de l'application mobile"],
], [93, 135, CW - 228], small=True))
sub("Démarrer et contrôler")
code(".\\scripts\\local.ps1 start\n.\\scripts\\local.ps1 ops\n.\\scripts\\local.ps1 check")
story.append(p("Le premier démarre API, web et Redis dans Docker. Le deuxième démarre les interfaces de contrôle et Node-RED. Le troisième vérifie le code et exécute les tests. Le worker Prefect se lance séparément avec le script ci-dessous, dans un terminal dédié."))
code(".\\scripts\\control-services.ps1 flow")
sub("Afficher la prévision sans passer par le site")
code(".venv\\Scripts\\python.exe -m maroc_connect.cli forecast")
sub("Accéder à Kubernetes ou arrêter la démo")
code(".\\scripts\\kubernetes.ps1 forward\n# Dans un autre terminal :\n.venv\\Scripts\\python.exe scripts/smoke.py --url http://127.0.0.1:8080")
story.append(p("Le tunnel Kubernetes doit rester ouvert pour utiliser le port 8080. Pour arrêter les conteneurs : <font name='Code'>.\\scripts\\local.ps1 stop</font>. Les volumes sont conservés ; les serveurs Python et le cluster kind sont indépendants de cet arrêt.", "SmallGuide"))
source("README.md et scripts/local.ps1. Les liens exigent des services actifs sur ce poste.")

# 11 - Réentraînement.
page(11, "Comment entraîner une meilleure version", "Réentraîner signifie réapprendre avec une version identifiée des données et des réglages, puis vérifier si le résultat mérite une mise en service.")
sub("Le cycle normal")
story.append(table(["Étape", "Action et résultat attendu"], [
    ["1. Acquérir", "Télécharger la nouvelle publication ANRT et vérifier dates, unités et empreinte. Un contenu identique n'est pas réécrit."],
    ["2. Reproduire", "Exécuter DVC. Les dépendances modifiées sont recalculées ; les autres utilisent le cache."],
    ["3. Examiner", "Comparer aux références et au champion sur des fenêtres communes. Lire les erreurs, pas seulement un score."],
    ["4. Promouvoir", "La commande promote refuse un candidat sous les seuils, ou devenu incohérent avec le code ou les données."],
    ["5. Déployer", "Donner un tag unique à l'image, tester en staging puis mettre à jour les pods. Garder la dernière version saine."],
], [92, CW - 92]))
sub("Les contrôles configurés aujourd'hui", "MASE au plus égale à 1 ; gain de MAE d'au moins 5 % face à la dernière valeur ; dégradation face au champion limitée à 2 % ; latence de prévision en processus au plus de 100 ms au percentile 95. Ces seuils sont des règles du projet, pas une promesse de délai réseau public.")
code(".venv\\Scripts\\python.exe -m maroc_connect.cli acquire\n.\\scripts\\local.ps1 train\n.venv\\Scripts\\python.exe -m maroc_connect.cli promote")
story.append(p("Après promotion, renseigner le nouvel identifiant dans <b>IMAGE_TAG</b> du fichier local .env, puis reconstruire et déployer. Le modèle déjà chargé par l'API ne change pas silencieusement. Sauvegarder aussi les releases avec DVC et le registre MLflow."))
sub("Si une nouvelle version pose problème", "Revenir à l'image précédente dans Kubernetes, vérifier sa version et refaire un appel de contrôle. Le rollback d'image agit sur le service ; le rollback du pointeur local prépare une reconstruction. Ils doivent être réconciliés avec le registre.")
story.append(note("Ce qui s'est passé dans la première livraison", "Le workflow Prefect a abouti ; Node-RED l'a déclenché jusqu'à l'état COMPLETED. Une seconde exécution DVC a réutilisé le cache. Aucune promotion automatique n'est effectuée par le bouton."))
source("params.yaml, reports/prefect-run.json, node-red-trigger.json et docs/RUNBOOK.md.")

# 12 - Limites, repères, sources.
page(12, "Ce qui est prêt, ce qui reste à faire", "La première version démontre un parcours MLOps local. Elle ne doit pas être présentée comme un service public déjà exploité à grande échelle.")
story.append(table(["Prêt et vérifié", "Encore à valider ou à provisionner"], [
    ["Données, modèles et traçabilité", "Qualité prospective à l'arrivée de nouvelles publications"],
    ["API, Django et déploiement local", "Hébergement public, domaine, TLS et identité des utilisateurs"],
    ["DVC local et historique web SQLite", "Stockage objet durable, PostgreSQL, sauvegarde et restauration"],
    ["Trois réplicas de l'API et rollback", "HPA avec métriques et réseau appliquant les NetworkPolicies"],
    ["Orange évalué et Expo compilé", "KNIME exécuté, ouverture Orange sur un autre poste et téléphone réel"],
    ["Fichier de CI préparé", "Exécution distante de la CI sur GitHub"],
], [CW / 2, CW / 2], small=True))
sub("Les mots à retenir")
story.append(p("<b>Pipeline</b> : suite d'étapes identifiées. <b>Artefact</b> : fichier produit. <b>Release</b> : version retenue pour le service. <b>Validation</b> : choix des réglages. <b>Test</b> : jugement sur des données réservées. <b>Rollback</b> : retour arrière. <b>Staging</b> : environnement de vérification avant diffusion.", "TableGuide"))
sub("Pour retrouver les preuves", "<b>README.md</b> : commandes et organisation.<br/><b>reports/validation-status.json</b> : synthèse des contrôles réalisés.<br/><b>reports/evaluation.json</b> : scores et prévisions de test.<br/><b>docs/TP-COVERAGE.md</b> : lien avec les TP et adaptations.<br/><b>docs/RUNBOOK.md</b> : exploitation, sauvegarde et retour arrière.")
story.append(p("Source externe : <link href='https://www.data.gov.ma/data/fr/dataset/parc-de-l-internet-2006-2022' color='#087f70'>ANRT - Parc de l'Internet, portail data.gov.ma</link>, licence ODbL. Le guide utilise les rapports locaux de la release v0.1.0 du 7 décembre 2026 ; il ne suppose pas que les services restent démarrés après cette date.", "SmallGuide"))
story.append(note("Pour présenter le projet en 30 secondes", "« J'ai construit une application qui prévoit le parc Internet marocain. Les données et expériences sont versionnées, l'entraînement est orchestré, le candidat est contrôlé avant promotion, puis l'API est déployée et testée avec Docker et Kubernetes. La référence saisonnière gagne pour l'instant ; les modèles IA restent comparables et réentraînables. »"))

doc = GuideDoc(str(OUT), pagesize=A4, rightMargin=MARGIN, leftMargin=MARGIN,
               topMargin=58, bottomMargin=49, title="Maroc Connect - Guide simple", author="Projet Laribi Taha")
doc.build(story, onFirstPage=page_frame, onLaterPages=page_frame)
print(OUT)

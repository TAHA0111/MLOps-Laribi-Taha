"""Assemble le bilan mesure et le rapport PDF depuis les fichiers du projet."""
import hashlib
import html
import json
import re
from pathlib import Path
from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.styles import ParagraphStyle, getSampleStyleSheet
from reportlab.lib.units import cm
from reportlab.lib.pagesizes import A4
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak, Image, KeepTogether

RACINE = Path(__file__).resolve().parents[1]
validation = json.loads((RACINE / 'logs/validation-navigateur.json').read_text(encoding='utf-8'))
assert len(validation['tests']) == 10 and all(t['resultat'] == 'OK' for t in validation['tests'])
refs = validation['references']
trace = (RACINE / 'logs/trace.txt').read_text(encoding='utf-8')
assert all(ref in trace for ref in refs.values())
empreinte = hashlib.sha256((RACINE / 'api/models/model.pkl').read_bytes()).hexdigest()

bilan = f'''# TP11 - Bilan

Etudiant : Laribi Taha. Date : 2 decembre 2026.
Parcours : React Native / Expo. Appareil : Chrome, viewport mobile 390 x 844.
API utilisee pour les captures : conteneur Docker `fraude-tp11`, image `fraude-api:tp11`.
Le modele est celui du TP10, non reentraine.

## Contrat (etape 3)

| Champ envoye | Type | Bornes |
|---|---|---|
| montant | nombre fini | strictement > 0 et <= 1 000 000 MAD |
| anciennete | entier | 0 a 600 mois |
| freq_24h | entier | 0 a 500 operations |
| nuit | entier | 0 ou 1 |

| Champ renvoye | Type | Sens |
|---|---|---|
| fraude | booleen | vrai si probabilite non arrondie > 0,5 |
| probabilite | nombre | probabilite arrondie a quatre decimales |
| version_modele | chaine | 1.0.0 |
| id_requete | chaine | reference de huit caracteres hexadecimaux |

Codes : 200 succes ; 401 cle absente/invalide ; 422 donnees invalides ;
429 limite depassee. POST /v1/predict avec X-API-Key et Content-Type JSON.
Champs inconnus refuses. Formulaire Django : montant minimal 0,01 MAD.

Adresse du poste au test : Wi-Fi **172.20.10.2**, /health repond 200 depuis le LAN.
Navigateur et serveurs web : localhost:8000. Emulateur Android : 10.0.2.2:8000.
Telephone : IP Wi-Fi du poste:8000, meme reseau. Preuve : logs/adresse-lan.txt.

## Flask et Django (etapes 4 a 9)

| Test | Flask v1 | Flask v2 | Django |
|---|---|---|---|
| Mme Benali | fraude, 0.8899 | fraude, 0.8899 | fraude, 0.8899, historique |
| montant = -5 | accepte, 0.0011 | refuse avant prediction | refuse sans appel API |
| montant = abc | message de saisie | message de saisie | erreur formulaire |
| API arretee | fonctionne | fonctionne, 0.8899 | service indisponible |

Deux autres dossiers Django : (250, 84, 1, jour) -> 0.0 ;
(12000, 2, 15, nuit) -> 1.0. L'administration contient trois verifications
apres ces trois dossiers valides ; le test -5 n'ajoute aucune ligne.
Le test automatise Django confirme que les entrees invalides n'appellent pas l'API.
Les captures de l'administration montrent la reference et les valeurs conservees.

## Couche service, cinq situations (etape 12)

Les essais Node contactent reellement le conteneur et le serveur muet ;
chaque resultat est controle par une assertion. Voir logs/service-cinq-cas.txt.

| Situation | Message / resultat mesure |
|---|---|
| Benali | fraude=true, probabilite=0.8899, version et reference |
| montant=-5 | Donnees saisies invalides. |
| mauvaise cle | Application non autorisee. |
| port ferme 8999 | Pas de connexion au service. |
| serveur muet 8998 | Le service ne repond pas, reessayez. (environ 3 s) |

## Plan de tests (etape 17)

| # | Test | Obtenu | Capture dans captures/ |
|---|---|---|---|
| 1 | Benali mobile | fraude, 0.8899, version et reference | mobile-3-resultat.png |
| 2 | montant=-5 | Donnees saisies invalides. | mobile-4-erreur.png |
| 3 | mauvaise cle | Application non autorisee. | mobile-mauvaise-cle.png |
| 4 | conteneur arrete | Pas de connexion au service. ; Django indisponible | mobile-api-arretee.png ; django-api-arretee.png |
| 5 | API muette | Le service ne repond pas, reessayez. apres 8 s | mobile-api-muette.png |
| 6 | sans CORS | Pas de connexion au service. ; Chrome bloque OPTIONS | mobile-sans-cors.png ; cors-console.png |
| 7 | Django montant=-5 | erreur formulaire, aucune prediction | django-negatif.png |
| 8 | mode avion telephone | Non applicable : parcours navigateur, aucun telephone utilise | sans objet |

Le test 4 arrete reellement le conteneur. Le test 6 lance temporairement un
second conteneur sans ORIGINES_WEB, puis restaure le conteneur normal.
Pour la mauvaise cle, l'automatisation remplace seulement l'en-tete sortant
de la requete du navigateur ; pour le serveur muet, elle redirige la requete
vers le vrai port 8998. Aucun message d'erreur n'est simule dans l'ecran.
Le chargement est capture en retardant la livraison d'une vraie reponse de
1,5 s ; le resultat provient du modele execute dans le conteneur.
Les quatre etats sont dans mobile-1-attente.png a mobile-4-erreur.png.

## Conteneur et trace (etapes 15 et 16)

Reference application : **{refs['mobile']}**. Reference Django : **{refs['django']}**.
Les deux references sont presentes dans logs/conteneur.txt et logs/trace.txt ;
la reference Django figure aussi dans l'administration.

{trace}

La capture trace-reference-journal.png presente ces lignes reelles extraites
de docker logs. Le journal ne contient ni montant, ni anciennete, ni frequence.
Les preflights CORS autorisent 8081 et 8082, et refusent 9999.
Voir logs/cors.txt et logs/cors-navigateur.txt.

## Verification et livraison

- API et Flask : 19 tests passes.
- Django : 5 tests passes, dont validation sans appel et protection CSRF.
- Service JavaScript : 8 tests passes, dont timeout apres en-tetes recus.
- Lint Expo, verification TypeScript et compilation web : reussis.
- Navigateur : 10 scenarios groupes passes, 21 captures reelles.
- Image Docker construite, API testee en conteneur ; configuration CORS restauree.
- Bonus APK et test telephone : non realises ; non requis pour le parcours web.
- .env, SQLite, identifiants admin, dependances et builds exclus de Git et de l'archive.

SHA-256 du modele : {empreinte}
'''
(RACINE / 'bilan-tp11.md').write_text(bilan, encoding='utf-8')

font_dir = Path('C:/Windows/Fonts')
pdfmetrics.registerFont(TTFont('ArialTP', str(font_dir / 'arial.ttf')))
pdfmetrics.registerFont(TTFont('ArialTP-Bold', str(font_dir / 'arialbd.ttf')))
pdfmetrics.registerFontFamily('ArialTP', normal='ArialTP', bold='ArialTP-Bold', italic='ArialTP', boldItalic='ArialTP-Bold')
styles = getSampleStyleSheet()
styles.add(ParagraphStyle('CorpsTP', fontName='ArialTP', fontSize=9.5, leading=14, spaceAfter=8, textColor=colors.HexColor('#22304F')))
styles.add(ParagraphStyle('TitreTP', fontName='ArialTP-Bold', fontSize=21, leading=26, spaceAfter=18, textColor=colors.HexColor('#1B2A5B')))
styles.add(ParagraphStyle('SectionTP', fontName='ArialTP-Bold', fontSize=13, leading=18, spaceBefore=13, spaceAfter=8, textColor=colors.HexColor('#007D6B'), keepWithNext=True))
styles.add(ParagraphStyle('CelluleTP', fontName='ArialTP', fontSize=7.5, leading=10, textColor=colors.HexColor('#22304F')))
styles.add(ParagraphStyle('LegendeTP', fontName='ArialTP', fontSize=8.5, leading=12, alignment=TA_CENTER, spaceBefore=5, spaceAfter=8))
story = []
largeur = A4[0] - 3.2 * cm

def texte(s):
    s = html.escape(s)
    s = re.sub(r'\*\*(.+?)\*\*', r'<b>\1</b>', s)
    s = re.sub(r'`([^`]+)`', r'<font color="#006B5B">\1</font>', s)
    return s

def ajouter_md(contenu):
    lignes = contenu.splitlines(); i = 0
    while i < len(lignes):
        l = lignes[i].strip()
        if not l: i += 1; continue
        if l.startswith('|'):
            table = []
            while i < len(lignes) and lignes[i].strip().startswith('|'):
                cellules = [c.strip() for c in lignes[i].strip().strip('|').split('|')]
                if not all(re.fullmatch(r'[-: ]+', c) for c in cellules):
                    table.append([Paragraph(texte(c), styles['CelluleTP']) for c in cellules])
                i += 1
            n = len(table[0]); t = Table(table, colWidths=[largeur/n]*n, repeatRows=1, hAlign='LEFT')
            t.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#DDEDEB')),
                ('GRID',(0,0),(-1,-1),0.35,colors.HexColor('#CFD8E3')),('VALIGN',(0,0),(-1,-1),'TOP'),
                ('LEFTPADDING',(0,0),(-1,-1),6),('RIGHTPADDING',(0,0),(-1,-1),6),
                ('TOPPADDING',(0,0),(-1,-1),6),('BOTTOMPADDING',(0,0),(-1,-1),6)]))
            story.extend([t, Spacer(1,9)]); continue
        if l.startswith('# '): story.append(Paragraph(texte(l[2:]), styles['TitreTP'])); i += 1; continue
        if l.startswith('## '): story.append(Paragraph(texte(l[3:]), styles['SectionTP'])); i += 1; continue
        bloc = [l]; i += 1
        if l.startswith('- '): bloc = ['• ' + l[2:]]
        else:
            while i < len(lignes) and lignes[i].strip() and not lignes[i].lstrip().startswith(('#', '|', '- ')):
                bloc.append(lignes[i].strip()); i += 1
        story.append(Paragraph(texte(' '.join(bloc)), styles['CorpsTP']))

ajouter_md((RACINE / 'compte-rendu.md').read_text(encoding='utf-8'))
story.append(PageBreak()); ajouter_md(bilan)

def image(nom, w, h):
    p = RACINE / 'captures' / (nom + '.png')
    im = Image(str(p)); rapport = min(w/im.imageWidth, h/im.imageHeight)
    im.drawWidth = im.imageWidth*rapport; im.drawHeight = im.imageHeight*rapport
    im.hAlign = 'CENTER'; return im

story.append(PageBreak()); story.append(Paragraph('Captures - Flask : observer puis corriger', styles['TitreTP']))
for nom, legende in [('flask-v1-negatif', 'Flask v1 : -5 accepte, probabilite 0.0011.'), ('flask-v2-negatif', 'Flask v2 : -5 refuse avant prediction.')]:
    story.extend([image(nom, largeur, 8.6*cm), Paragraph(legende, styles['LegendeTP'])])
story.append(PageBreak()); story.append(Paragraph('Captures - Django et disponibilite', styles['TitreTP']))
for nom, legende in [('django-benali', 'Benali : resultat et reference enregistres.'), ('django-api-arretee', 'API arretee : message clair, aucun resultat enregistre.')]:
    story.extend([image(nom, largeur, 8.6*cm), Paragraph(legende, styles['LegendeTP'])])
story.append(PageBreak()); story.append(Paragraph('Captures - Administration et trace', styles['TitreTP']))
story.extend([image('django-administration', largeur, 10*cm), Paragraph('Historique reel : trois dossiers valides ; toutes les colonnes sont visibles dans le PNG original.', styles['LegendeTP']),
              image('trace-reference-journal', largeur, 9*cm), Paragraph('Les references des clients sont retrouvees dans les lignes reelles du conteneur.', styles['LegendeTP'])])
for titre, noms in [
    ('Mobile - Attente et chargement', ['mobile-1-attente', 'mobile-2-chargement']),
    ('Mobile - Resultat et saisie invalide', ['mobile-3-resultat', 'mobile-4-erreur']),
    ('Mobile - Cle et connexion', ['mobile-mauvaise-cle', 'mobile-api-arretee']),
    ('Mobile - Delai et CORS', ['mobile-api-muette', 'mobile-sans-cors'])]:
    story.append(PageBreak()); story.append(Paragraph(titre, styles['TitreTP']))
    story.append(Table([[image(n, largeur/2 - 9, 19*cm) for n in noms]], colWidths=[largeur/2]*2))
    story.append(Paragraph('Captures reelles dans Chrome, format mobile 390 x 844. Originals dans captures/.', styles['LegendeTP']))

def pied(c, doc):
    c.saveState(); c.setStrokeColor(colors.HexColor('#DCE3EE')); c.line(1.6*cm, 1.4*cm, A4[0]-1.6*cm, 1.4*cm)
    c.setFont('ArialTP',8); c.setFillColor(colors.HexColor('#667085'))
    c.drawString(1.6*cm, 0.95*cm, 'Laribi Taha  |  TP11  |  02/12/2026')
    c.drawRightString(A4[0]-1.6*cm, 0.95*cm, str(doc.page)); c.restoreState()

sortie = RACINE / 'Compte_rendu_TP11_Laribi_Taha.pdf'
SimpleDocTemplate(str(sortie), pagesize=A4, leftMargin=1.6*cm, rightMargin=1.6*cm,
                  topMargin=1.6*cm, bottomMargin=1.8*cm,
                  title='TP11 - Applications web et mobile', author='Laribi Taha').build(story, onFirstPage=pied, onLaterPages=pied)
print('Bilan et PDF generes :', sortie)

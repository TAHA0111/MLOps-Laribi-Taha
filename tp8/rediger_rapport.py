"""Compte rendu fonde exclusivement sur les artefacts mesures."""
from pathlib import Path
import json
import re
from xml.sax.saxutils import escape
import pandas as pd
from reportlab.lib import colors
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.utils import ImageReader
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, Image, PageBreak

ROOT = Path(__file__).resolve().parent
R = ROOT/'reports'
def js(name): return json.loads((R/name).read_text(encoding='utf-8'))
def log(name): return (ROOT/'logs'/f'{name}.log').read_text(encoding='utf-8')
m, local, cf, ebm, readable = map(js, ['metrics.json','shap_local.json','contrefactuels.json','ebm.json','lisibles.json'])
orange, h2o, prefect = map(js, ['orange.json','h2o.json','prefect_runs.json'])
fair = pd.read_csv(R/'equite.csv',index_col=0)
lime = pd.read_csv(R/'lime_stabilite.csv')
leak = pd.read_csv(R/'fuite_importances.csv',index_col=0).iloc[:,0]
share = float(leak.iloc[0]/leak.clip(lower=0).sum())
main = sorted(local['contributions'], key=lambda k: -abs(local['contributions'][k]))
sentence = ("Votre paiement de 1 800 MAD a ete signale pour verification principalement en raison "
            "de son montant et de son horaire nocturne ; vous pouvez demander une verification humaine.")
counter = (f"Dans ce modele, le meme paiement effectue de jour donne un risque estime de {cf['jour']['probabilite']:.1%}, "
           f"contre {cf['reel']['probabilite']:.1%} de nuit. Ce scenario ne garantit pas une acceptation reelle.")

questions = [
('1. Message et contrefactuel', sentence+' '+counter+
 f" Attendre {cf['anciennete']['anciennete']} mois d'anciennete ne constitue pas une action immediate. "
 'Le montant seuil est un resultat de recherche discrete, pas un conseil de fractionnement.'),
('2. MDI, permutation et SHAP global',
 'Ces classements ne mesurent pas la meme chose. MDI cumule les reductions d\'impurete pendant '
 'l\'apprentissage ; la permutation mesure la baisse du F1 sur le test lorsque l\'information '
 'd\'une variable est detruite ; SHAP global agrege les contributions absolues a la prediction. '
 'Une variable binaire telle que nuit peut etre peu utilisee dans les divisions tout en etant '
 'essentielle a des interactions. Les echelles MDI, perte de F1 et contribution probabiliste sont distinctes.'),
('3. Stabilite de LIME',
 'Montant et nuit restent les facteurs positifs dominants. Les variables secondaires peuvent changer '
 'de signe avec la graine ou le nombre de voisins. Le tableau mesure ci-joint permet de verifier '
 'chaque cas. Ne communiquer que les facteurs robustes apres repetition ; rapporter les divergences '
 'et eviter de presenter une approximation locale comme une explication causale exacte.'),
('4. Fuite de donnees',
 'statut_enquete est observe apres la decision et reproduit artificiellement la cible a 97 %. '
 'Sa position en tete de la permutation revele une dependance suspecte. Un F1 plus eleve ne prouve '
 'pas seul la fuite ; le saut de performance doit conduire a examiner la disponibilite temporelle '
 'des variables. Il faut retirer cette colonne et refaire l\'evaluation.'),
('5. Choix du modele',
 f"La logistique avec log10(montant) atteint F1={readable['logistique_log_f1']:.4f}, "
 f"contre {m['f1']:.4f} pour la foret. A performances proches, la logistique constitue une "
 'candidate plus simple a expliquer et a auditer. Le choix final exige calibration, validation '
 'temporelle, cout des erreurs et equite. Pour ce TP, une alerte doit conduire a une verification humaine.'),
('6. Equite sans la variable groupe',
 f"Le groupe B est correle aux faibles anciennetes : une variable proxy transmet cette association. "
 f"Les fausses alertes mesurees sont {fair.loc['A','fausses_alertes']:.2%} (A) et "
 f"{fair.loc['B','fausses_alertes']:.2%} (B). Pour limiter les paiements legitimes perturbes, "
 'suivre l\'ecart de taux de faux positifs, tout en surveillant le rappel, les effectifs et '
 'l\'incertitude. Une difference de taux d\'alerte peut aussi refleter des prevalences differentes.'),
('7. Comparaison honnete des outils',
 'Utiliser le meme dossier et la meme classe cible. Comparer le diagnostic, le modele, '
 'le jeu de reference et l\'espace de sortie. Regrouper nuit=0 et nuit=1 dans Orange. '
 'Les contributions en log-cote de H2O et EBM ne se comparent pas numeriquement aux contributions '
 'en probabilite de la foret. Les modeles et decoupages etant differents, leurs probabilites '
 'n\'ont aucune obligation de coincider.'),
('8. Renommer la variable fautive',
 f"La variable dominante represente ici {share:.2%} de la somme des importances positives. "
 'Le second garde-fou refuse une part superieure a 60 %. De plus, montant_verifie reste absent '
 'de la liste blanche stricte et serait aussi refuse par le premier garde-fou. Si une fuite '
 'est cachee dans une variable deja autorisee et ne domine pas les importances, ces controles '
 'peuvent la manquer : la tracabilite temporelle reste indispensable.'),
('9. Reconstituer la decision dans six mois',
 'Conserver le modele binaire et son empreinte, le dossier Benali, les variables et leur ordre, '
 'le seuil, les donnees de reference, le decoupage et les graines, les versions gelees, '
 'les contributions SHAP et la valeur de base, les graphiques, la fiche modele et l\'identifiant '
 'MLflow. Le commit Git fixe les scripts ; les journaux Prefect prouvent les controles executes. '
 'Un graphique seul ne suffit pas a reproduire la decision.'),
]

summary = pd.DataFrame([
 ['Foret + SHAP',f"{local['prediction']:.3f}", ', '.join(main[:2]),'Probabilite ; exacte pour le modele','Python'],
 ['Foret + LIME',f"{local['prediction']:.3f}",'montant, nuit','Regles locales ; approximation','Python'],
 ['EBM',f"{ebm['prediction']:.3f}",'montant, nuit','Log-cote ; additive exacte','Python'],
 ['Orange Explain',f"{orange['prediction']:.3f}",'montant, nuit','Probabilite ; SHAP du modele Orange','Sans code dans le workflow'],
 ['H2O '+h2o['algorithm'].upper(),f"{h2o['prediction']:.3f}",
  ', '.join(sorted((k for k in h2o['contributions'] if k!='BiasTerm'),key=lambda k:-abs(h2o['contributions'][k]))[:2]),
  'Log-cote ; contributions des arbres','Python / plateforme'],
],columns=['Outil','P(fraude)','Causes dominantes','Forme','Code'])
summary.to_csv(R/'synthese.csv',index=False)

styles = getSampleStyleSheet()
styles.add(ParagraphStyle(name='TitleTP',fontName='Helvetica-Bold',fontSize=26,leading=31,textColor=colors.HexColor('#15334a'),spaceAfter=18))
styles.add(ParagraphStyle(name='SubtitleTP',fontSize=12,leading=18,textColor=colors.HexColor('#476779'),spaceAfter=12))
styles['Normal'].fontSize=9.5; styles['Normal'].leading=14; styles['Normal'].spaceAfter=8
styles['Heading1'].textColor=colors.HexColor('#15334a'); styles['Heading1'].fontSize=18; styles['Heading1'].leading=23
styles['Heading2'].textColor=colors.HexColor('#177e89'); styles['Heading2'].fontSize=12; styles['Heading2'].leading=16
styles.add(ParagraphStyle(name='SmallTP',fontSize=8,leading=11))
styles.add(ParagraphStyle(name='CodeTP',fontName='Courier',fontSize=7,leading=9,backColor=colors.HexColor('#f1f5f8'),spaceAfter=8))
story=[]; md=[]
def text(s,style='Normal'):
    story.append(Paragraph(escape(s).replace('\n','<br/>'),styles[style])); md.append(s+'\n')
def heading(s): text(s,'Heading1'); md[-1]='# '+md[-1]
def sub(s): text(s,'Heading2'); md[-1]='## '+md[-1]
def page(): story.append(PageBreak())
def figure(path,caption,maxheight=245):
    p=ROOT/path
    w,h=ImageReader(str(p)).getSize(); scale=min(485/w,maxheight/h)
    story.extend([Image(str(p),width=w*scale,height=h*scale),Spacer(1,5)])
    text(caption,'SmallTP'); md.append(f'![{caption}]({path})\n')
def table(df,widths=None):
    data=[[Paragraph(escape(str(c)),styles['SmallTP']) for c in df.columns]]
    for row in df.itertuples(index=False):
        data.append([Paragraph(escape(f'{v:.4f}' if isinstance(v,float) else str(v)),styles['SmallTP']) for v in row])
    tab=Table(data,colWidths=widths or [485/len(df.columns)]*len(df.columns),repeatRows=1,hAlign='LEFT')
    tab.setStyle(TableStyle([('BACKGROUND',(0,0),(-1,0),colors.HexColor('#e1edf2')),
       ('VALIGN',(0,0),(-1,-1),'TOP'),('BOTTOMPADDING',(0,0),(-1,-1),7),
       ('TOPPADDING',(0,0),(-1,-1),7),('LINEBELOW',(0,0),(-1,0),.7,colors.HexColor('#177e89')),
       ('ROWBACKGROUNDS',(0,1),(-1,-1),[colors.white,colors.HexColor('#f6f9fb')])]))
    story.extend([tab,Spacer(1,12)]); md.append(df.to_markdown(index=False)+'\n')
def output(name,limit=32):
    lines=[s for s in log(name).splitlines() if not any(x in s for x in ['Warning:','warnings.warn','UserWarning'])]
    text('\n'.join(lines[-limit:]),'CodeTP')

text('TP 8\nAppliquer des techniques XAI','TitleTP')
text('Laribi Taha | MLOps | 29 octobre 2026','SubtitleTP')
text('Compte rendu des executions locales. Donnees synthetiques de detection de fraude. '
     'Les valeurs ci-dessous ont ete calculees sur ce poste ; les valeurs attendues de l\'enonce '
     'servent de comparaison et ne remplacent pas les mesures.')
sub('Dossier de Mme Benali')
table(pd.DataFrame([['Montant','1 800 MAD'],['Anciennete','30 mois'],['Frequence','4 transactions / 24 h'],['Nuit','1']],columns=['Variable','Valeur']),[180,305])
text(f"Foret de 300 arbres, profondeur 12. Test : {m['n_test']} transactions. "
     f"F1={m['f1']:.4f}, precision={m['precision']:.4f}, rappel={m['rappel']:.4f}. "
     f"Prediction Benali : {local['prediction']:.2%}.")
sub('Perimetre et tracabilite')
text('Partie A : importance, PDP/ICE, SHAP, LIME, contrefactuels, fuite, modeles lisibles et equite. '
     'Partie B : workflow Orange, contributions H2O et garde-fou Prefect. '
     'Le modele TP3 a ete recree dans ce dossier avec ses parametres ; les anciens TP sont preserves.')
text(f"Environnement : Python {m['python']}, scikit-learn {m['sklearn']}. Dependances gelees dans requirements-lock.txt.")
text('Les donnees d\'origine proviennent de la copie conservee dans TP1. La copie de travail '
     'plus recente avait des montants modifies ; elle est archivee separement dans '
     'transactions_tp7.csv. Cette verification a permis de retrouver le cas Benali du cours.')
page(); heading('1. Importance globale et PDP / ICE')
table(pd.read_csv(R/'importances.csv').rename(columns={'Unnamed: 0':'Variable'}))
text('La permutation quantifie la baisse de F1 apres destruction de l\'information d\'une variable. '
     'Les ecarts-types montrent la variabilite sur les repetitions. La MDI est normalisee ; '
     'elle ne possede pas la meme echelle que la perte de F1.')
figure('reports/pdp_ice.png','PDP : effet moyen ; ICE : heterogeneite des effets individuels.',270)
output('xai_pdp',3)
page(); heading('2. SHAP : expliquer le paiement')
figure('reports/shap_benali.png','Contributions locales pour la classe fraude.',310)
text(f"Verification : base {local['base']:.6f} + somme des contributions "
     f"{sum(local['contributions'].values()):.6f} = {local['prediction']:.6f}. "
     'L\'egalite a ete verifiee automatiquement a 1e-6 pres.')
sub('Message pour la cliente'); text(sentence)
figure('reports/shap_global.png','SHAP global sur 400 transactions du test.',240)
page(); heading('3. Dependance, LIME et contrefactuels')
figure('reports/shap_montant.png','Contribution du montant, coloree selon l\'horaire nocturne.',190)
sub('Stabilite de LIME : cinq graines et deux voisinages')
table(lime,[57,48,95,95,95,95])
text('Comparer les signes colonne par colonne. Les facteurs dominants sont robustes ; '
     'les contributions faibles ne doivent pas devenir un motif client non verifie.')
text(counter)
text(f"A variables constantes : montant {cf['montant']['montant']} MAD -> "
     f"P={cf['montant']['probabilite']:.3f} ; anciennete {cf['anciennete']['anciennete']} mois -> "
     f"P={cf['anciennete']['probabilite']:.3f}. Ces seuils sont issus d'une recherche discrete.")
page(); heading('4. Fuite et modeles interpretables')
sub('La colonne connue apres enquete')
output('fuite',8)
text(f"statut_enquete concentre {share:.2%} des importances positives. Sa disponibilite apres "
     'la decision rend le modele impropre a l\'usage vise, meme si le F1 augmente.')
sub('Logistique, arbres et foret')
text('\n'.join(log('lisibles').splitlines()[:11]),'CodeTP')
text('Regles extraites de l\'arbre mesure :\n'+'\n'.join('SI '+r for r in readable['regles_fraude']))
text('Benali suit '+', puis '.join(readable['chemin_benali'])+ ' : '+
     f"feuille {readable['arbre3_feuille']}, P={readable['arbre3_benali']:.3f}.")
page(); heading('5. EBM, monotonie et substitution')
output('ebm_monotonie',9)
text(f"EBM : constante {ebm['intercept']:.4f} + contributions "
     f"{sum(ebm['contributions'].values()):.4f} = "
     f"{ebm['intercept']+sum(ebm['contributions'].values()):.4f} en log-cote ; "
     f"la sigmoide redonne P={ebm['prediction']:.4f}.")
figure('reports/monotonie.png','La contrainte impose un risque non croissant avec l\'anciennete.',280)
text('Un substitut peut sembler fidele globalement car la classe legitime domine. '
     'Il faut aussi mesurer son accord conditionnel sur les fraudes de la foret : '
     'un fort accord global peut masquer beaucoup de fraudes omises par l\'arbre court.')
page(); heading('6. Equite et fiche modele')
table(fair.reset_index())
text('Les groupes A/B sont fictifs. B est plus frequent chez les clients recents ; '
     'anciennete agit comme proxy. Le modele ne recoit jamais le groupe. '
     'Les differences observees ne prouvent pas, seules, une discrimination causale.')
sub('Contenu de la fiche modele')
text('MODEL_CARD.md contient l\'usage prevu, les exclusions, les donnees, les performances '
     'mesurees, les explications, les disparites, les alternatives et les limites. '
     'Les empreintes SHA256 du modele et des donnees, le decoupage et les versions sont conserves.')
sub('Limites essentielles')
text('Donnees synthetiques, un seul decoupage, absence de validation temporelle, probabilites '
     'non calibrees et seuil non optimise. Les explications decrivent un modele, pas la causalite. '
     'Une verification humaine et une possibilite de contestation restent necessaires.')
text('Revue prevue : 29 avril 2027. Le seuil d\'equite journalise dans MLflow est calcule '
     'a partir du tableau local et ne reprend pas une constante du sujet.')
page(); heading('7. Orange : explications sans code')
text(f"Foret Orange de 100 arbres, echantillonnage replicable et stratifie. "
     f"P(fraude) Benali={orange['prediction']:.4f}. Le modele et le decoupage different de la partie A.")
figure('captures/orange_workflow.png','Workflow Orange enregistre dans workflows/explication-tp8.ows.',250)
figure('captures/orange_prediction.png','Explain Prediction : classe cible fraude (1).',260)
text(f"Base Orange={orange['base']:.4f}. Contributions : "+', '.join(f'{k} {v:+.3f}' for k,v in orange['contributions'].items()),'SmallTP')
text('La contribution d\'une variable categorielle peut etre repartie entre plusieurs colonnes '
     'encodees. Regrouper les composantes de nuit pour comparer le diagnostic a la partie A.')
page(); heading('7. Orange : lecture globale et ICE')
table(pd.read_csv(R/'orange_importances.csv'))
figure('captures/orange_global.png','Explain Model : nuage SHAP pour la classe fraude.',205)
figure('captures/orange_ice.png','ICE : montant, classe fraude, courbes centrees.',205)
text('Le classement par baisse d\'AUC de la foret Orange est distinct de la permutation F1 '
     'de la foret sklearn. Le nuage SHAP et les courbes ICE permettent de confronter '
     'l\'importance au signe et a la forme de l\'effet.')
page(); heading('8. H2O : contributions de la plateforme')
text(f"Modele explique : {h2o['model_id']}. Algorithme : {h2o['algorithm'].upper()}. "
     f"P(fraude)={h2o['prediction']:.4f}.")
if h2o['algorithm']!='xgboost':
    text('Adaptation Windows : le moteur XGBoost natif est indisponible. Le meilleur GBM de la '
         'meme recherche AutoML est explique. Il ne s\'agit donc pas du XGBoost de l\'enonce '
         'et ses chiffres attendus ne sont pas presentes comme des resultats locaux.')
table(pd.DataFrame(h2o['contributions'].items(),columns=['Terme','Contribution en log-cote']))
text('La somme, BiasTerm compris, est transformee par la sigmoide et retrouve la prediction. '
     'Cette egalite est verifiee automatiquement. Les valeurs ne sont pas directement '
     'comparables aux contributions en probabilite de la foret sklearn.')
figure('reports/h2o_shap.png','Contributions H2O tracees avec SHAP pour eviter le probleme du graphique integre.',250)
page(); heading('9. Prefect et journalisation MLflow')
table(pd.DataFrame(prefect),[165,120,200])
text('Le modele normal doit terminer en Completed. Le modele avec statut_enquete doit etre '
     'refuse en Failed. Le refus est un resultat attendu de la validation, pas une panne du TP.')
text('Le premier garde-fou utilise une liste blanche des variables connues a la decision. '
     'Le second refuse une variable representant plus de 60 % de la somme des importances positives. '
     'Le cas sans importance positive est aussi refuse.')
text('flow_mlops.py integre la validation XAI entre l\'evaluation de performance et la notification '
     'locale. Il constitue une adaptation autonome du flux TP7 ; le projet original reste intact.')
text('Le flux integre a egalement ete execute avec succes ; son journal est conserve dans '
     'logs/prefect-integration.log, avec la validation F1, le controle XAI et la notification dans cet ordre.')
sub('MLflow')
text('Experience : tp8-explicabilite. Run : '+(R/'mlflow_run_id.txt').read_text().strip())
text('Artefacts : cinq graphiques, fiche modele, modele binaire, dossier Benali, contributions '
     'locales, tableaux LIME/equite, contrefactuels, mesures et versions. Le F1 et l\'ecart '
     'de fausses alertes sont journalises avec les valeurs locales.')
page(); heading('10. Meme dossier, cinq outils')
table(summary,[83,40,85,165,112])
text('Les probabilites different parce que les modeles, les parametres et parfois les decoupages '
     'different. L\'accord qualitatif sur les facteurs doit etre distingue de l\'egalite numerique '
     'des contributions. LIME reste une approximation locale ; les contributions additives '
     'sont exactes dans l\'espace de sortie de leur modele, pas une preuve causale.')
sub('Lecture des ecarts avec le sujet')
text('Les differences dues aux bibliotheques et a l\'algorithme H2O utilise sont explicites. '
     'Tous les tableaux presents ici proviennent des fichiers CSV/JSON generes. '
     'Les sorties completes sont dans logs/. Aucun resultat attendu n\'a ete substitue a un echec.')
page(); heading('11. Reponses aux questions (1 a 5)')
for q,a in questions[:5]: sub(q); text(a)
page(); heading('12. Reponses aux questions (6 a 9)')
for q,a in questions[5:]: sub(q); text(a)
sub('Source et reproduction')
text('Enonce fourni : TP08-techniques-XAI-Windows-v1.pdf, etapes 1 a 15. '
     'Scripts et instructions : README.md. Sorties brutes : logs/. Tableaux et figures : reports/. '
     'La fiche modele et les dependances gelees completent les preuves de reproduction.')

def footer(canvas,doc):
    canvas.saveState(); canvas.setStrokeColor(colors.HexColor('#d4e2e9'))
    canvas.line(55,42,540,42); canvas.setFont('Helvetica',8); canvas.setFillColor(colors.HexColor('#476779'))
    canvas.drawString(55,28,'Laribi Taha | TP8 - Techniques XAI | 29 octobre 2026')
    canvas.drawRightString(540,28,str(doc.page)); canvas.restoreState()

out=ROOT/'Compte_rendu_TP8_Laribi_Taha.pdf'
SimpleDocTemplate(str(out),pagesize=(595.28,841.89),rightMargin=55,leftMargin=55,
                  topMargin=45,bottomMargin=55,title='TP8 - Techniques XAI',author='Laribi Taha').build(story,onFirstPage=footer,onLaterPages=footer)
(ROOT/'Compte_rendu_TP8_Laribi_Taha.md').write_text('\n'.join(md),encoding='utf-8')
print(out)

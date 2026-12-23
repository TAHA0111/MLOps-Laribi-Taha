"""Construit le compte rendu PDF et l'archive du projet sans environnements locaux."""
from pathlib import Path
import json
import zipfile

from reportlab.lib import colors
from reportlab.lib.enums import TA_CENTER
from reportlab.lib.pagesizes import A4
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import mm
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, PageBreak
from xml.sax.saxutils import escape

from .common import ROOT, config


def build_pdf():
    c = config()
    out = ROOT/'compte-rendu.pdf'
    styles = getSampleStyleSheet()
    styles.add(ParagraphStyle(name='Cover', parent=styles['Title'], alignment=TA_CENTER, textColor=colors.HexColor('#16324f'), spaceAfter=14))
    styles.add(ParagraphStyle(name='Answer', parent=styles['BodyText'], leading=14, spaceAfter=8))
    story = [Spacer(1, 30*mm), Paragraph('TP de synthèse 2 — Projet Remboursement', styles['Cover']),
             Paragraph(escape(c['identite']['nom'])+' · '+escape(c['identite']['matricule']), styles['Heading2']),
             Spacer(1, 10*mm), Paragraph('Compte rendu généré à partir des exécutions et preuves du projet.', styles['BodyText']),
             Spacer(1, 5*mm), Paragraph('<b>Limite outil :</b> Orange3 n’était pas installé. Les réponses D5–D6 utilisent scikit-learn comme comparaison de remplacement ; D5 et F11 ne constituent pas des exécutions Orange.', styles['BodyText']), PageBreak()]
    answers = ROOT/'reports/reponses'
    for path in sorted(answers.glob('*.json')):
        row=json.loads(path.read_text(encoding='utf-8'))
        story.append(Paragraph(escape(row['question']),styles['Heading2']))
        story.append(Paragraph(escape(row['reponse']),styles['Answer']))
        proofs=', '.join(row.get('preuves',[]))
        if proofs: story.append(Paragraph('<font color="#52677d"><b>Preuves :</b> '+escape(proofs)+'</font>',styles['BodyText']))
        story.append(Spacer(1,4*mm))
    def footer(canvas, doc):
        canvas.saveState(); canvas.setFont('Helvetica',8); canvas.setFillColor(colors.grey)
        canvas.drawString(18*mm,12*mm,'TP de synthèse 2 · Remboursement')
        canvas.drawRightString(192*mm,12*mm,f'Page {doc.page}'); canvas.restoreState()
    SimpleDocTemplate(str(out),pagesize=A4,rightMargin=18*mm,leftMargin=18*mm,topMargin=18*mm,bottomMargin=19*mm,title='Compte rendu TP de synthèse 2').build(story,onFirstPage=footer,onLaterPages=footer)
    return out


def build_zip():
    out=ROOT.parent/f"synthese2-{config()['identite']['matricule']}.zip"
    excluded=['/.venv/','/mlartifacts/','/mlflow.db','/__pycache__/','/.pytest_cache/','/logs/','/build/']
    with zipfile.ZipFile(out,'w',zipfile.ZIP_DEFLATED,compresslevel=6) as z:
        for p in ROOT.rglob('*'):
            if not p.is_file() or p.resolve()==out.resolve(): continue
            rel='/'+str(p.relative_to(ROOT)).replace('\\','/')
            if any(x in rel for x in excluded): continue
            if rel.endswith('.pyc') or rel.endswith('.log'): continue
            z.write(p,Path(ROOT.name)/p.relative_to(ROOT))
    return out


if __name__=='__main__':
    print(build_pdf()); print(build_zip())

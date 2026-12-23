"""Construire, calculer et rendre les vrais widgets Orange du TP8, hors ecran."""
import os
os.environ.setdefault('QT_QPA_PLATFORM','offscreen')
from pathlib import Path
import json
import time
import pickle
import numpy as np
import pandas as pd
from AnyQt.QtWidgets import QApplication, QGraphicsView
from AnyQt.QtCore import Qt
from AnyQt.QtGui import QFontDatabase, QFont
from Orange.data import Table
from Orange.evaluation.scoring import AUC
from Orange.widgets.data.owfile import OWFile
from Orange.widgets.data.owdatasampler import OWDataSampler
from Orange.widgets.model.owrandomforest import OWRandomForest
from Orange.widgets.utils.filedialogs import RecentPath
from orangecontrib.explain.widgets.owexplainprediction import OWExplainPrediction, run as run_local
from orangecontrib.explain.widgets.owexplainmodel import OWExplainModel
from orangecontrib.explain.widgets.owpermutationimportance import OWPermutationImportance
from orangecontrib.explain.widgets.owice import OWICE, run as run_ice
from orangewidget.workflow.discovery import widget_desc_from_module
from orangecanvas.scheme import Scheme, SchemeNode, SchemeLink
from orangecanvas.canvas.scene import CanvasScene

ROOT=Path(__file__).resolve().parents[1]
os.chdir(ROOT)
app=QApplication.instance() or QApplication([])
app.setStyle('Fusion')
for font in ['arial.ttf','arialbd.ttf','ariali.ttf']:
    QFontDatabase.addApplicationFont('C:/Windows/Fonts/'+font)
app.setFont(QFont('Arial',10))
cache=ROOT/'tmp/orange'
cache.mkdir(parents=True,exist_ok=True)
def cached(name,compute):
    path=cache/(name+'.pkl')
    if path.exists():
        with path.open('rb') as f: return pickle.load(f)
    value=compute()
    with path.open('wb') as f: pickle.dump(value,f)
    return value

class State:
    def set_progress_value(self,v): app.processEvents()
    def set_status(self,v): pass
    def is_interruption_requested(self): return False

def screenshot(widget,name,w=1100,h=650):
    widget.resize(w,h); widget.show(); app.processEvents()
    widget.grab().save(str(ROOT/'captures'/name))
    widget.hide()

# Le format TAB encode explicitement types et role de la cible, sans ambiguite CSV.
df=pd.read_csv('data/transactions.csv')
header='montant\tanciennete\tfreq_24h\tnuit\tfraude\ncontinuous\tcontinuous\tcontinuous\t0 1\t0 1\n\t\t\t\tclass\n'
(ROOT/'data/transactions_orange.tab').write_text(header+df.to_csv(sep='\t',index=False,header=False),encoding='utf-8')
(ROOT/'data/benali_orange.tab').write_text('montant\tanciennete\tfreq_24h\tnuit\ncontinuous\tcontinuous\tcontinuous\t0 1\n\t\t\t\n1800\t30\t4\t1\n',encoding='utf-8')
data=Table(str(ROOT/'data/transactions_orange.tab'))
cas=Table(str(ROOT/'data/benali_orange.tab'))
assert data.domain.class_var.name=='fraude' and data.domain.class_var.is_discrete

widgets={}
def create(cls,settings=None):
    widget=cls.__new__(cls,stored_settings=settings)
    widget.__init__()
    app.processEvents()
    return widget
widgets['file']=create(OWFile,{'recent_paths':[RecentPath(str(ROOT/'data/transactions_orange.tab'),None,None)],'source':0})
widgets['cas']=create(OWFile,{'recent_paths':[RecentPath(str(ROOT/'data/benali_orange.tab'),None,None)],'source':0})
sampler=widgets['sampler']=create(OWDataSampler,{'sampleSizePercentage':75,'stratify':True,'use_seed':True})
sampler.set_data(data)
remaining,sampled=sampler.indices
train,test=data[sampled],data[remaining]
assert len(train)==3750 and len(test)==1250
forest=widgets['forest']=create(OWRandomForest,{'n_estimators':100,'use_random_state':True})
model=forest.create_learner()(train)
print('Modele Orange entraine',len(train),'test',len(test),flush=True)

local=widgets['local']=OWExplainPrediction()
local.set_background_data(train); local.set_data(cas); local.set_model(model)
local.target_index=1; local._target_combo.setCurrentIndex(1)
result=cached('local',lambda:run_local(cas,train,model,State()))
local.on_done(result)
names=[a.name for a in result.transformed_data.domain.attributes]
contributions=dict(zip(names,map(float,result.values[1][0])))
prob=float(result.predictions[0,1]); base=float(result.base_value[1])
assert abs(base+sum(contributions.values())-prob)<1e-5
output=dict(prediction=prob,base=base,contributions=contributions,n_train=len(train),n_test=len(test))
(ROOT/'reports/orange.json').write_text(json.dumps(output,indent=2),encoding='utf-8')
screenshot(local,'orange_prediction.png')
print('Prediction Orange',output,flush=True)

importance=widgets['importance']=OWPermutationImportance()
importance.set_data(test); importance.set_model(model)
index=importance._score_combo.findText('AUC')
if index>=0:
    importance.score_index=index; importance._score_combo.setCurrentIndex(index)
res=cached('importance',lambda:importance.run(test,model,AUC,5,State()))
importance.on_done(res)
pd.DataFrame({'variable':res.names,'baisse_auc':res.x.mean(axis=1),'ecart_type':res.x.std(axis=1)}).to_csv('reports/orange_importances.csv',index=False)
screenshot(importance,'orange_importance.png')
print('Importance Orange terminee',flush=True)

global_=widgets['global']=OWExplainModel()
global_.set_data(test); global_.set_model(model)
global_.target_index=1; global_._target_combo.setCurrentIndex(1)
global_.on_done(cached('global',lambda:global_.run(test,model,State())))
screenshot(global_,'orange_global.png')
print('SHAP global Orange termine',flush=True)

ice=widgets['ice']=OWICE()
ice.set_data(test); ice.set_model(model); ice.domain=test.domain
ice._setup_controls(); ice.feature=test.domain['montant']; ice.target_index=1
ice._target_combo.setCurrentIndex(1)
ice.on_done(cached('ice',lambda:run_ice(test,ice.feature,model,State())))
screenshot(ice,'orange_ice.png')
print('ICE Orange termine',flush=True)

scheme=Scheme(title='TP8 - Explicabilite de la fraude',description='Mme Benali - classe fraude 1 - Laribi Taha')
positions={'file':(0,0),'sampler':(180,0),'forest':(360,0),'importance':(560,-160),
           'global':(560,0),'ice':(560,160),'local':(360,280),'cas':(0,280)}
nodes={}
for key,widget in widgets.items():
    desc=widget_desc_from_module(widget.__class__.__module__)
    props=widget.settingsHandler.pack_data(widget)
    node=SchemeNode(desc,title={'file':'Transactions (cible fraude)','cas':'Mme Benali'}.get(key,desc.name),position=positions[key],properties=props)
    scheme.add_node(node); nodes[key]=node
for src,output,dst,input_ in [
    ('file','Data','sampler','Data'),('sampler','Data Sample','forest','Data'),
    ('forest','Model','importance','Model'),('sampler','Remaining Data','importance','Data'),
    ('forest','Model','global','Model'),('sampler','Remaining Data','global','Data'),
    ('forest','Model','ice','Model'),('sampler','Remaining Data','ice','Data'),
    ('forest','Model','local','Model'),('sampler','Data Sample','local','Background Data'),
    ('cas','Data','local','Data')]:
    scheme.add_link(SchemeLink(nodes[src],output,nodes[dst],input_))
scheme.save_to(str(ROOT/'workflows/explication-tp8.ows'),pickle_fallback=True)
from orangecanvas.registry import WidgetRegistry
registry=WidgetRegistry()
for node in nodes.values(): registry.register_widget(node.description)
loaded=Scheme()
loaded.load_from(str(ROOT/'workflows/explication-tp8.ows'),registry=registry)
assert len(loaded.nodes)==8 and len(loaded.links)==11
assert all(node.properties for node in loaded.nodes)

# Rendu par le CanvasScene Orange reel : pas une reconstitution graphique.
scene=CanvasScene(); scene.set_scheme(scheme)
view=QGraphicsView(scene); view.setRenderHint(__import__('AnyQt.QtGui',fromlist=['QPainter']).QPainter.Antialiasing)
view.resize(1150,700); view.show(); app.processEvents()
view.fitInView(scene.itemsBoundingRect().adjusted(-40,-40,40,40),Qt.KeepAspectRatio)
app.processEvents(); view.grab().save(str(ROOT/'captures/orange_workflow.png'))
view.hide()
print('Workflow sauvegarde et cinq widgets rendus.',flush=True)
for widget in widgets.values():
    if hasattr(widget,'shutdown'): widget.shutdown()
    widget.deleteLater()
app.processEvents()

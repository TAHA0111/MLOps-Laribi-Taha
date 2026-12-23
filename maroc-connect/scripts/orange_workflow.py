"""À exécuter avec un environnement Orange3 : construit un vrai workflow et évalue sa régression."""
import os

os.environ.setdefault("QT_QPA_PLATFORM", "offscreen")
from pathlib import Path

import numpy as np
from AnyQt.QtWidgets import QApplication
from Orange.data import Table
from Orange.widgets.data.owfile import OWFile
from Orange.widgets.evaluate.owtestandscore import OWTestAndScore
from Orange.widgets.model.owrandomforest import OWRandomForest
from Orange.widgets.utils.filedialogs import RecentPath
from orangecanvas.scheme import Scheme, SchemeLink, SchemeNode
from orangewidget.workflow.discovery import widget_desc_from_module

from maroc_connect.common import write_json

root = Path(__file__).resolve().parents[1]
app = QApplication.instance() or QApplication([])


def widget(cls, settings):
    value = cls.__new__(cls, stored_settings={"__version__": cls.settings_version, **settings})
    value.__init__()
    return value


train_path = root / "workflows/lowcode/train.tab"
val_path = root / "workflows/lowcode/validation.tab"
train, validation = Table(str(train_path)), Table(str(val_path))
assert train.domain.class_var.name == "growth" and train.domain.class_var.is_continuous
widgets = [
    widget(OWFile, {"recent_paths": [RecentPath(str(train_path), None, None)], "source": 0}),
    widget(OWFile, {"recent_paths": [RecentPath(str(val_path), None, None)], "source": 0}),
    widget(OWRandomForest, {"n_estimators": 120, "use_max_depth": True, "max_depth": 3, "use_random_state": True}),
    widget(OWTestAndScore, {"resampling": OWTestAndScore.TestOnTest}),
]
learner = widgets[2].create_learner()
model = learner(train)
prediction = model(validation)
write_json(root / "reports/benchmark-orange.json", {"engine": "Orange", "mae_growth": float(np.abs(validation.Y - prediction).mean()),
    "train_rows": len(train), "validation_rows": len(validation), "holdout_used": False,
    "protocol": "Origine fixe, mêmes fichiers que les autres comparaisons low-code.", "target": "growth",
    "implementation": "Learner natif du widget OWRandomForest, mêmes réglages que le workflow graphique",
    "seed": 0, "resampling": "TestOnTest", "settings_version": OWTestAndScore.settings_version})
scheme = Scheme(title="Maroc Connect · Validation chronologique", description="Données train et validation séparées. Aucune partition aléatoire. Cible : croissance en abonnements.")
nodes = []
for value, title, position in zip(widgets, ["Passé · entraînement", "Futur · validation", "Forêt · régression", "Test sur données séparées"], [(0, 0), (0, 180), (220, 0), (450, 100)], strict=True):
    node = SchemeNode(widget_desc_from_module(value.__class__.__module__), title=title, position=position,
                      properties=value.settingsHandler.pack_data(value))
    scheme.add_node(node)
    nodes.append(node)
for source, channel, target, input_channel in [(0, "Data", 2, "Data"), (0, "Data", 3, "Data"), (1, "Data", 3, "Test Data"), (2, "Learner", 3, "Learner")]:
    scheme.add_link(SchemeLink(nodes[source], channel, nodes[target], input_channel))
scheme.save_to(str(root / "workflows/maroc-connect.ows"), pickle_fallback=True)
for value in widgets:
    value.deleteLater()
app.processEvents()
print("Workflow Orange créé et modèle réellement évalué.")

"""
Fabrique de modeles : un seul endroit qui sait construire chacun des
algorithmes compares en Phase B a partir des hyperparametres de params.yaml.

Familles couvertes (>= 3 familles imposees par l'enonce) :
  * modele lineaire      : logistic   (LogisticRegression)
  * plus proches voisins : knn        (KNeighborsClassifier)
  * arbre seul           : arbre      (DecisionTreeClassifier)
  * boosting de gradient : hgb        (HistGradientBoostingClassifier)
  * vecteurs de support  : svc        (SVC)
  * bayesien naif        : gnb        (GaussianNB)
  * reseau de neurones   : mlp        (MLPClassifier)

RandomForestClassifier et LightGBM sont INTERDITS par l'enonce : ils
n'apparaissent nulle part dans ce projet.
"""

from sklearn.ensemble import HistGradientBoostingClassifier
from sklearn.linear_model import LogisticRegression
from sklearn.naive_bayes import GaussianNB
from sklearn.neighbors import KNeighborsClassifier
from sklearn.neural_network import MLPClassifier
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler
from sklearn.svm import SVC
from sklearn.tree import DecisionTreeClassifier

# Nom interne -> (libelle lisible, famille d'algorithme)
ALGORITHMES = {
    "logistic": ("Regression logistique", "modele lineaire"),
    "knn": ("K plus proches voisins (k=15)", "plus proches voisins"),
    "arbre": ("Arbre de decision", "arbre de decision seul"),
    "hgb": ("HistGradientBoosting (boosting)", "boosting de gradient"),
    "svc": ("SVC a noyau RBF", "vecteurs de support"),
    "gnb": ("Bayesien naif gaussien", "bayesien naif"),
    "mlp": ("Reseau de neurones (MLP)", "reseau de neurones simple"),
}


def construire(algorithme, hyperparametres=None, mise_a_echelle=False):
    """
    Construit un estimateur non entraine.

    algorithme       : cle du dict ALGORITHMES
    hyperparametres  : dict d'hyperparametres (issu de params.yaml)
    mise_a_echelle   : True -> on encapsule dans un Pipeline avec StandardScaler
                       (les distances et la SVM en ont besoin). Le scaler est
                       entraine sur les donnees d'ENTRAINEMENT uniquement :
                       aucune information du test ne fuite.
    """
    hp = dict(hyperparametres or {})

    if algorithme == "logistic":
        estimateur = LogisticRegression(
            C=hp.get("C", 1.0),
            max_iter=int(hp.get("max_iter", 3000)),
            solver=hp.get("solver", "lbfgs"),
        )
    elif algorithme == "knn":
        estimateur = KNeighborsClassifier(
            n_neighbors=int(hp.get("n_neighbors", 15)),
            weights=hp.get("weights", "uniform"),
        )
    elif algorithme == "arbre":
        estimateur = DecisionTreeClassifier(
            max_depth=hp.get("max_depth", None),
            min_samples_leaf=int(hp.get("min_samples_leaf", 1)),
            min_samples_split=int(hp.get("min_samples_split", 2)),
            ccp_alpha=float(hp.get("ccp_alpha", 0.0)),
            random_state=int(hp.get("random_state", 42)),
        )
    elif algorithme == "hgb":
        estimateur = HistGradientBoostingClassifier(
            max_iter=int(hp.get("max_iter", 300)),
            learning_rate=float(hp.get("learning_rate", 0.1)),
            max_depth=hp.get("max_depth", None),
            min_samples_leaf=int(hp.get("min_samples_leaf", 20)),
            l2_regularization=float(hp.get("l2_regularization", 0.0)),
            random_state=int(hp.get("random_state", 42)),
        )
    elif algorithme == "svc":
        estimateur = SVC(
            C=float(hp.get("C", 1.0)),
            kernel=hp.get("kernel", "rbf"),
            gamma=hp.get("gamma", "scale"),
            random_state=int(hp.get("random_state", 42)),
        )
    elif algorithme == "gnb":
        estimateur = GaussianNB()
    elif algorithme == "mlp":
        estimateur = MLPClassifier(
            hidden_layer_sizes=tuple(hp.get("hidden_layer_sizes", (64, 32))),
            alpha=float(hp.get("alpha", 0.0001)),
            max_iter=int(hp.get("max_iter", 600)),
            random_state=int(hp.get("random_state", 42)),
        )
    else:
        raise ValueError(f"algorithme inconnu : {algorithme}")

    if mise_a_echelle:
        # Pipeline : le StandardScaler est ajuste sur X_train uniquement.
        return make_pipeline(StandardScaler(), estimateur)
    return estimateur

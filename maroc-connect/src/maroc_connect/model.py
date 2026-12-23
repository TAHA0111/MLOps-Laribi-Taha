from __future__ import annotations

import numpy as np
from sklearn.base import BaseEstimator, RegressorMixin
from sklearn.ensemble import HistGradientBoostingRegressor, RandomForestRegressor
from sklearn.linear_model import Ridge
from sklearn.pipeline import make_pipeline
from sklearn.preprocessing import StandardScaler

FEATURES = ["level", "delta_1", "delta_2", "delta_3", "delta_4", "mean_delta_4", "quarter_sin", "quarter_cos"]


class ReferenceForecaster(RegressorMixin, BaseEstimator):
    """Référence déterministe empaquetée avec le même contrat que les modèles appris."""

    def __init__(self, kind="seasonal", drift_amount=0.0):
        self.kind = kind
        self.drift_amount = drift_amount

    def fit(self, X, y=None):
        self.n_features_in_ = len(FEATURES)
        return self

    def predict(self, X):
        X = np.asarray(X, dtype=float)
        delta = X[:, 4] if self.kind == "seasonal" else self.drift_amount if self.kind == "drift" else 0
        return np.maximum(0, X[:, 0] + delta)


def features(history, next_quarter: int) -> np.ndarray:
    values = np.asarray(history, dtype=float)
    if len(values) < 5 or not np.isfinite(values).all():
        raise ValueError("Cinq observations finies au minimum sont nécessaires.")
    delta = np.diff(values)[-4:][::-1]
    return np.array([values[-1], *delta, delta.mean(),
                     np.sin(2 * np.pi * next_quarter / 4), np.cos(2 * np.pi * next_quarter / 4)])


class GrowthForecaster(RegressorMixin, BaseEstimator):
    """L'estimateur apprend la variation ; predict renvoie un niveau d'abonnements."""

    def __init__(self, kind="ridge_100", seed=42):
        self.kind = kind
        self.seed = seed

    def fit(self, X, y):
        X, y = np.asarray(X, dtype=float), np.asarray(y, dtype=float)
        if self.kind.startswith("ridge_"):
            self.estimator_ = make_pipeline(StandardScaler(), Ridge(alpha=float(self.kind.split("_")[1])))
        elif self.kind == "forest":
            self.estimator_ = RandomForestRegressor(n_estimators=120, max_depth=3, min_samples_leaf=5,
                                                    random_state=self.seed, n_jobs=1)
        elif self.kind == "boosting":
            self.estimator_ = HistGradientBoostingRegressor(max_iter=80, max_leaf_nodes=5, l2_regularization=10,
                                                           min_samples_leaf=8, random_state=self.seed)
        else:
            raise ValueError(f"Modèle inconnu : {self.kind}")
        self.estimator_.fit(X, y - X[:, 0])
        self.n_features_in_ = len(FEATURES)
        return self

    def predict(self, X):
        X = np.asarray(X, dtype=float)
        return np.maximum(0, X[:, 0] + self.estimator_.predict(X))


def supervised(frame):
    values = frame.subscriptions.to_numpy(dtype=float)
    quarters = frame.quarter.str[-1].astype(int).to_numpy()
    X = np.array([features(values[:i], quarters[i]) for i in range(5, len(values))])
    return X, values[5:]


def predict_next(history, quarter: int, kind: str, seed=42) -> float:
    values = history.subscriptions.to_numpy(dtype=float)
    if kind == "naive":
        return float(values[-1])
    if kind == "drift":
        return max(0.0, float(values[-1] + (values[-1] - values[0]) / (len(values) - 1)))
    if kind == "seasonal":
        # Croissance du même trimestre l'année précédente, et non répétition du niveau.
        return max(0.0, float(values[-1] + values[-4] - values[-5]))
    X, y = supervised(history)
    model = GrowthForecaster(kind, seed).fit(X, y)
    return float(model.predict(features(values, quarter).reshape(1, -1))[0])

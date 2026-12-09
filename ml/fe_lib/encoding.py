"""Variables catégorielles à forte cardinalité : encodages et risques de fuite.

  acquisition_campaign : ~600 modalités, fréquences très inégales (loi de Zipf)
  postal_prefix        : 95 départements

  * one-hot           : 600 colonnes creuses, modalités rares inutilisables
  * frequency encoding: remplace la modalité par sa fréquence -> aucune fuite (n'utilise pas la cible)
  * target encoding   : remplace par le taux de churn de la modalité -> FUITE si calculé sur les
                        lignes mêmes qu'on entraîne ; solution : cross-fitting (sklearn.TargetEncoder)
                        et lissage vers la moyenne globale pour les modalités rares
  * leave-one-out     : moyenne de la cible SANS la ligne courante ; fuite subtile (voir TP)
"""
from __future__ import annotations

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin


class FrequencyEncoder(BaseEstimator, TransformerMixin):
    """Remplace chaque modalité par sa fréquence relative dans le jeu d'entraînement."""

    def fit(self, X, y=None):
        X = pd.DataFrame(X)
        self.columns_ = list(X.columns)
        self.maps_ = {c: X[c].astype(str).value_counts(normalize=True) for c in self.columns_}
        return self

    def transform(self, X):
        X = pd.DataFrame(X, columns=self.columns_)
        return np.column_stack([X[c].astype(str).map(self.maps_[c]).fillna(0.0).to_numpy()
                                for c in self.columns_])

    def get_feature_names_out(self, input_features=None):
        return np.array([f"{c}_freq" for c in self.columns_])


def naive_target_encode(train: pd.DataFrame, col: str, target: str = "churn") -> pd.Series:
    """À NE PAS FAIRE : moyenne de la cible calculée sur les lignes qu'on encode (fuite directe)."""
    return train[col].map(train.groupby(col)[target].mean())


def smoothed_target_encode(train: pd.DataFrame, apply_to: pd.DataFrame, col: str, target: str = "churn",
                           m: float = 20.0) -> pd.Series:
    """Target encoding lissé : (n * moyenne_modalité + m * moyenne_globale) / (n + m).

    À appliquer sur un jeu DIFFÉRENT de celui qui a servi à calculer les moyennes.
    """
    # TODO (TP) : à implémenter — voir l'énoncé du TP
    raise NotImplementedError


def leave_one_out_encode(train: pd.DataFrame, col: str, target: str = "churn") -> pd.Series:
    """Moyenne de la cible de la modalité, en excluant la ligne courante.

    Piège : pour une modalité donnée, la valeur encodée est plus BASSE quand y=1 et plus HAUTE
    quand y=0 -> un arbre peut « lire » la cible. À n'utiliser qu'avec du bruit ou en cross-fitting.
    """
    # TODO (TP) : à implémenter — voir l'énoncé du TP
    raise NotImplementedError


def leakage_demo(train: pd.DataFrame, valid: pd.DataFrame, col: str = "acquisition_campaign",
                 target: str = "churn") -> pd.DataFrame:
    """Compare l'AUC train/valid d'un modèle à 1 variable selon l'encodage : la fuite se voit à l'écart."""
    from sklearn.metrics import roc_auc_score
    from sklearn.tree import DecisionTreeClassifier

    variants = {
        "frequency": (train[col].map(train[col].value_counts(normalize=True)),
                      valid[col].map(train[col].value_counts(normalize=True)).fillna(0)),
        "target_naif": (naive_target_encode(train, col, target),
                        valid[col].map(train.groupby(col)[target].mean()).fillna(train[target].mean())),
        "target_lisse": (smoothed_target_encode(train, train, col, target),
                         smoothed_target_encode(train, valid, col, target)),
        "leave_one_out": (leave_one_out_encode(train, col, target),
                          valid[col].map(train.groupby(col)[target].mean()).fillna(train[target].mean())),
    }
    from sklearn.preprocessing import TargetEncoder   # la solution du pipeline : cross-fitting
    te = TargetEncoder(cv=5, random_state=0)
    variants["target_crossfit_sklearn"] = (
        pd.Series(te.fit_transform(train[[col]], train[target]).ravel(), index=train.index),
        pd.Series(te.transform(valid[[col]]).ravel(), index=valid.index))
    rows = []
    for name, (xt, xv) in variants.items():
        clf = DecisionTreeClassifier(max_depth=6, min_samples_leaf=20, random_state=0)
        xt_, xv_ = xt.to_numpy().reshape(-1, 1), xv.to_numpy().reshape(-1, 1)
        clf.fit(xt_, train[target])
        rows.append((name, roc_auc_score(train[target], clf.predict_proba(xt_)[:, 1]),
                     roc_auc_score(valid[target], clf.predict_proba(xv_)[:, 1])))
    out = pd.DataFrame(rows, columns=["encodage", "auc_train", "auc_valid"]).round(4)
    out["ecart"] = (out["auc_train"] - out["auc_valid"]).round(4)
    return out

"""Sélection de variables : trois familles, un coût et une stabilité très différents.

  Filtres (rapides, sans modèle)    : variance quasi nulle, corrélation |r| > seuil, chi², VIF
  Embarquées (un modèle)            : importance Random Forest, permutation, Lasso (L1) + SelectFromModel
  Wrappers (beaucoup de modèles)    : RFE / RFECV, forward / backward (SequentialFeatureSelector)

Toutes travaillent ici sur les features NUMÉRIQUES transformées (après imputation) pour rester
comparables ; les catégorielles et le texte sont évalués par blocs dans le TP.
"""
from __future__ import annotations

import time

import numpy as np
import pandas as pd
from sklearn.ensemble import RandomForestClassifier
from sklearn.feature_selection import (RFECV, SelectFromModel, SequentialFeatureSelector, VarianceThreshold,
                                       chi2)
from sklearn.impute import SimpleImputer
from sklearn.inspection import permutation_importance
from sklearn.linear_model import LogisticRegression
from sklearn.model_selection import TimeSeriesSplit
from sklearn.preprocessing import MinMaxScaler, StandardScaler

from fe_lib import SEED


def prepare_numeric(train: pd.DataFrame, cols: list[str]) -> pd.DataFrame:
    """Imputation médiane apprise sur le train (les filtres ne gèrent pas les NaN)."""
    imp = SimpleImputer(strategy="median").fit(train[cols])
    return pd.DataFrame(imp.transform(train[cols]), columns=cols, index=train.index)


# ----------------------------------------------------------------------------- filtres
def low_variance(X: pd.DataFrame, threshold: float = 1e-3) -> list[str]:
    """Colonnes à variance (après mise à l'échelle 0-1) inférieure au seuil."""
    Xs = MinMaxScaler().fit_transform(X)
    keep = VarianceThreshold(threshold).fit(Xs).get_support()
    return [c for c, k in zip(X.columns, keep) if not k]


def correlated_pairs(X: pd.DataFrame, threshold: float = 0.9, method: str = "spearman") -> pd.DataFrame:
    """Paires de features plus corrélées que le seuil (Pearson : linéaire ; Spearman : monotone)."""
    # TODO (TP) : à implémenter — voir l'énoncé du TP
    raise NotImplementedError


def drop_correlated(X: pd.DataFrame, y: pd.Series, threshold: float = 0.9) -> list[str]:
    """Dans chaque paire trop corrélée, retire la feature la moins liée à la cible."""
    pairs = correlated_pairs(X, threshold)
    rel = X.corrwith(y, method="spearman").abs()
    drop = set()
    for a, b in pairs[["feature_a", "feature_b"]].itertuples(index=False):
        if a in drop or b in drop:
            continue
        drop.add(a if rel[a] < rel[b] else b)
    return sorted(drop)


def chi2_scores(X: pd.DataFrame, y: pd.Series) -> pd.DataFrame:
    """Test du chi² (features positives requises -> mise à l'échelle 0-1)."""
    stat, p = chi2(MinMaxScaler().fit_transform(X), y)
    return pd.DataFrame({"feature": X.columns, "chi2": stat, "p_value": p}).sort_values("chi2", ascending=False)


def vif(X: pd.DataFrame) -> pd.DataFrame:
    """Variance Inflation Factor : VIF_j = 1 / (1 - R²_j), R²_j = régression de x_j sur les autres.

    VIF > 10 : multicolinéarité forte (coefficients linéaires instables, importances partagées).
    """
    # TODO (TP) : à implémenter — voir l'énoncé du TP
    raise NotImplementedError


# ----------------------------------------------------------------------------- embarquées
def rf_importance(X: pd.DataFrame, y: pd.Series) -> pd.Series:
    rf = RandomForestClassifier(n_estimators=200, min_samples_leaf=20, n_jobs=-1, random_state=SEED).fit(X, y)
    return pd.Series(rf.feature_importances_, index=X.columns).sort_values(ascending=False)


def permutation_rank(X_tr, y_tr, X_va, y_va) -> pd.Series:
    """Importance par permutation SUR LA VALIDATION : moins biaisée que l'importance d'impureté."""
    rf = RandomForestClassifier(n_estimators=200, min_samples_leaf=20, n_jobs=-1, random_state=SEED).fit(X_tr, y_tr)
    r = permutation_importance(rf, X_va, y_va, scoring="roc_auc", n_repeats=5, random_state=SEED, n_jobs=-1)
    return pd.Series(r.importances_mean, index=X_tr.columns).sort_values(ascending=False)


def lasso_select(X: pd.DataFrame, y: pd.Series, C: float = 0.05) -> list[str]:
    """Régression logistique L1 : les coefficients nuls sont éliminés."""
    # TODO (TP) : à implémenter — voir l'énoncé du TP
    raise NotImplementedError


# ----------------------------------------------------------------------------- wrappers
def rfecv_select(X: pd.DataFrame, y: pd.Series, min_features: int = 5) -> tuple[list[str], float]:
    """RFE avec validation croisée TEMPORELLE (ordre des lignes = ordre des snapshots). Retourne (features, secondes)."""
    t0 = time.time()
    est = RandomForestClassifier(n_estimators=100, min_samples_leaf=20, n_jobs=-1, random_state=SEED)
    sel = RFECV(est, step=2, cv=TimeSeriesSplit(n_splits=3), scoring="roc_auc",
                min_features_to_select=min_features, n_jobs=-1).fit(X, y)
    return [c for c, k in zip(X.columns, sel.get_support()) if k], time.time() - t0


def forward_select(X: pd.DataFrame, y: pd.Series, n: int = 10) -> tuple[list[str], float]:
    """Sélection forward (coûteuse : ~ n x p modèles entraînés)."""
    t0 = time.time()
    sfs = SequentialFeatureSelector(LogisticRegression(max_iter=1000, class_weight="balanced"),
                                    n_features_to_select=n, direction="forward",
                                    cv=TimeSeriesSplit(n_splits=3), scoring="roc_auc", n_jobs=-1)
    sfs.fit(StandardScaler().fit_transform(X), y)
    return [c for c, k in zip(X.columns, sfs.get_support()) if k], time.time() - t0


def stability(selections: dict[str, list[str]]) -> pd.DataFrame:
    """Nombre de méthodes qui retiennent chaque feature : les features consensuelles sont plus sûres."""
    allf = sorted(set().union(*selections.values()))
    tab = pd.DataFrame({m: [f in s for f in allf] for m, s in selections.items()}, index=allf)
    tab["votes"] = tab.sum(axis=1)
    return tab.sort_values("votes", ascending=False)

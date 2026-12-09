"""Pipeline de feature engineering reproductible : sklearn Pipeline + ColumnTransformer.

Chaque transformation est apprise sur le TRAIN uniquement (fit), puis appliquée telle quelle
(transform) en validation, en test et en production : c'est ce qui évite les fuites
« d'imputation » ou « de normalisation » et ce que l'on sérialise dans MLflow.
"""
from __future__ import annotations

from pathlib import Path

import numpy as np
import pandas as pd
from sklearn.base import BaseEstimator, TransformerMixin
from sklearn.compose import ColumnTransformer
from sklearn.decomposition import PCA, TruncatedSVD
from sklearn.ensemble import HistGradientBoostingClassifier, RandomForestClassifier
from sklearn.feature_extraction.text import TfidfVectorizer
from sklearn.impute import SimpleImputer
from sklearn.linear_model import LogisticRegression
from sklearn.pipeline import Pipeline
from sklearn.preprocessing import FunctionTransformer, OneHotEncoder, StandardScaler, TargetEncoder

from fe_lib import SEED
from fe_lib.encoding import FrequencyEncoder
from fe_lib.features import CAT_HIGH, CAT_LOW, NUMERIC, SKEWED, TEXT


class Winsorizer(BaseEstimator, TransformerMixin):
    """Écrête chaque colonne aux quantiles [low, high] APPRIS sur le train ; ajoute un indicateur d'outlier."""

    def __init__(self, low: float = 0.01, high: float = 0.99, add_indicator: bool = True):
        self.low, self.high, self.add_indicator = low, high, add_indicator

    def fit(self, X, y=None):
        X = np.asarray(X, dtype=float)
        self.lo_ = np.nanquantile(X, self.low, axis=0)
        self.hi_ = np.nanquantile(X, self.high, axis=0)
        self.n_features_in_ = X.shape[1]
        return self

    def transform(self, X):
        X = np.asarray(X, dtype=float)
        clipped = np.clip(X, self.lo_, self.hi_)
        if not self.add_indicator:
            return clipped
        return np.hstack([clipped, (X > self.hi_).astype(float)])

    def get_feature_names_out(self, input_features=None):
        names = list(input_features) if input_features is not None else [f"x{i}" for i in range(self.n_features_in_)]
        return np.array(names + ([f"{n}_outlier" for n in names] if self.add_indicator else []))


EMBEDDINGS_PATH = Path(__file__).resolve().parents[1] / "data" / "review_embeddings.parquet"


class PrecomputedEmbedding(BaseEstimator, TransformerMixin):
    """Texte -> vecteur dense LU dans une table pré-calculée hors ligne (texte, e0..eN).

    Le modèle de phrases (sentence-transformers) tourne UNE fois, avant l'entraînement
    par le formateur : ni le pipeline ni l'API n'embarquent de réseau de neurones.
    Un texte absent de la table (nouvel avis) donne un vecteur nul et est compté dans `n_unknown_`.
    """

    def __init__(self, path: str | None = None):
        self.path = path

    def fit(self, X, y=None):
        table = pd.read_parquet(self.path or EMBEDDINGS_PATH)
        self.dim_ = table.shape[1] - 1
        self.lookup_ = dict(zip(table["text"], table.drop(columns=["text"]).to_numpy(dtype=float)))
        return self

    def transform(self, X):
        texts = pd.Series(np.asarray(X).ravel()).fillna("").astype(str)
        zero = np.zeros(self.dim_)
        rows = [self.lookup_.get(t, zero) for t in texts]
        self.n_unknown_ = int(sum(t != "" and t not in self.lookup_ for t in texts))
        return np.vstack(rows)

    def get_feature_names_out(self, input_features=None):
        return np.array([f"emb_{i}" for i in range(self.dim_)])


def _log1p_names(transformer, names):
    return np.array([f"log_{n}" for n in names])


def build_preprocessor(numeric=None, skewed=None, cat_low=None, cat_high=None, text=TEXT,
                       high_card: str = "target", text_svd: int = 20,
                       text_mode: str = "tfidf") -> ColumnTransformer:
    """ColumnTransformer : numériques / asymétriques / catégorielles faibles / fortes / texte.

    text_mode : "tfidf" (TF-IDF + SVD, défaut), "embedding" (vecteurs pré-calculés + ACP)
    ou "both" (les deux blocs côte à côte).
    """
    skewed = [c for c in (skewed if skewed is not None else SKEWED)]
    numeric = [c for c in (numeric if numeric is not None else NUMERIC) if c not in skewed]
    cat_low = cat_low if cat_low is not None else CAT_LOW
    cat_high = cat_high if cat_high is not None else CAT_HIGH
    blocks = []
    # TODO (TP) : à implémenter — voir l'énoncé du TP
    raise NotImplementedError
    if text and text_mode in ("embedding", "both"):
        if text_mode == "embedding":
            blocks = [b for b in blocks if b[0] != "text"]
        blocks.append(("emb", Pipeline([("lookup", PrecomputedEmbedding()),
                                        ("pca", PCA(n_components=text_svd, random_state=SEED))]), text))
    return ColumnTransformer(blocks, remainder="drop", verbose_feature_names_out=True)


def _cast_types(X: pd.DataFrame) -> pd.DataFrame:
    """Types homogènes (bool/str) : évite les surprises entre entraînement et serving."""
    X = X.copy()
    for c in CAT_LOW + CAT_HIGH:
        if c in X:
            X[c] = X[c].astype(str)
    if TEXT in X:
        X[TEXT] = X[TEXT].fillna("").astype(str)
    return X


MODELS = {
    "logreg": lambda: LogisticRegression(max_iter=2000, C=0.5, class_weight="balanced"),
    "random_forest": lambda: RandomForestClassifier(n_estimators=300, min_samples_leaf=20, n_jobs=-1,
                                                    class_weight="balanced_subsample", random_state=SEED),
    "hgb": lambda: HistGradientBoostingClassifier(max_iter=300, learning_rate=0.05, max_leaf_nodes=31,
                                                  l2_regularization=1.0, random_state=SEED),
}


def build_pipeline(model: str = "hgb", **prep_kwargs) -> Pipeline:
    return Pipeline([("types", FunctionTransformer(_cast_types)),
                     ("prep", build_preprocessor(**prep_kwargs)),
                     ("model", MODELS[model]())])


def evaluate(pipe: Pipeline, X: pd.DataFrame, y: pd.Series) -> dict[str, float]:
    from sklearn.metrics import average_precision_score, brier_score_loss, roc_auc_score

    p = pipe.predict_proba(X)[:, 1]
    top = np.argsort(-p)[: max(1, int(0.1 * len(p)))]
    return {"auc": roc_auc_score(y, p), "pr_auc": average_precision_score(y, p),
            "brier": brier_score_loss(y, p),
            "precision_top10": float(np.asarray(y)[top].mean())}   # métier : on contacte les 10 % les plus à risque

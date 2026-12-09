"""Explicabilité : SHAP (global + local) et LIME (tabulaire + texte), au service de la VALIDATION des features.

Lecture « data engineer » d'une explication :
  * une feature qui écrase toutes les autres  -> suspicion de fuite (cf. crm_days_since_last_order)
  * un effet de signe contraire au métier       -> bug de feature (fenêtre, unité, jointure)
  * une feature construite à grands frais sans effet -> candidate à la suppression
"""
from __future__ import annotations

import matplotlib

matplotlib.use("Agg")
import matplotlib.pyplot as plt
import numpy as np
import pandas as pd

from fe_lib import SEED


def transform(pipe, X: pd.DataFrame) -> pd.DataFrame:
    """Applique les étapes de préparation du pipeline et renvoie un DataFrame aux noms lisibles."""
    Xt = pipe.named_steps["prep"].transform(pipe.named_steps["types"].transform(X))
    names = pipe.named_steps["prep"].get_feature_names_out()
    return pd.DataFrame(np.asarray(Xt, dtype=float), columns=names, index=X.index)


def shap_values(pipe, X: pd.DataFrame, background: pd.DataFrame | None = None):
    """Valeurs SHAP du modèle final (classe 'churn'), dans l'espace des features transformées.

    TreeExplainer pour les arbres (exact et rapide), LinearExplainer pour la régression logistique.
    """
    import shap

    model = pipe.named_steps["model"]
    Xt = transform(pipe, X)
    # TODO (TP) : à implémenter — voir l'énoncé du TP
    raise NotImplementedError
    return sv


def shap_plots(sv, out_prefix: str = "shap", max_display: int = 15) -> dict[str, plt.Figure]:
    """Bar (importance globale), beeswarm (importance + sens), waterfall (un client)."""
    import shap

    figs = {}
    for kind in ("bar", "beeswarm"):
        plt.figure()
        getattr(shap.plots, kind)(sv, max_display=max_display, show=False)
        figs[f"{out_prefix}_{kind}"] = plt.gcf()
    plt.figure()
    i = int(np.argmax(sv.values.sum(axis=1)))     # client le plus à risque de l'échantillon
    shap.plots.waterfall(sv[i], max_display=12, show=False)
    figs[f"{out_prefix}_waterfall_client_risque"] = plt.gcf()
    return figs


def shap_feature_audit(sv, dominance: float = 0.4) -> pd.DataFrame:
    """Importance globale (moyenne |SHAP|) et alertes de validation des features."""
    imp = pd.Series(np.abs(sv.values).mean(axis=0), index=sv.feature_names).sort_values(ascending=False)
    share = imp / imp.sum()
    out = pd.DataFrame({"mean_abs_shap": imp.round(5), "part": share.round(4)})
    out["alerte"] = np.where(share > dominance, "dominante : vérifier une fuite",
                             np.where(imp < 1e-4, "sans effet : candidate à la suppression", ""))
    return out


def effect_direction(sv, feature: str) -> float:
    """Corrélation (Spearman) entre la valeur d'une feature et sa contribution SHAP : le SENS de l'effet."""
    j = list(sv.feature_names).index(feature)
    return float(pd.Series(sv.data[:, j]).corr(pd.Series(sv.values[:, j]), method="spearman"))


def lime_tabular(pipe, X_train: pd.DataFrame, x_row: pd.DataFrame, num_features: int = 10):
    """Explication locale LIME : perturbe le client autour de lui et ajuste un modèle linéaire local."""
    from lime.lime_tabular import LimeTabularExplainer

    Xt_train = transform(pipe, X_train)
    model = pipe.named_steps["model"]
    # TODO (TP) : à implémenter — voir l'énoncé du TP
    raise NotImplementedError
    return exp


def lime_text(train: pd.DataFrame, text: str, text_col: str = "last_review_text", target: str = "churn",
              num_features: int = 6):
    """LIME sur le texte : quels mots du dernier avis poussent vers le churn ?"""
    from lime.lime_text import LimeTextExplainer
    from sklearn.feature_extraction.text import TfidfVectorizer
    from sklearn.linear_model import LogisticRegression
    from sklearn.pipeline import make_pipeline

    clf = make_pipeline(TfidfVectorizer(min_df=5, ngram_range=(1, 2), strip_accents="unicode"),
                        LogisticRegression(max_iter=1000, class_weight="balanced"))
    clf.fit(train[text_col].fillna(""), train[target])
    exp = LimeTextExplainer(class_names=["reste", "churn"], random_state=SEED).explain_instance(
        text, clf.predict_proba, num_features=num_features)
    return exp, clf


# ============================================================================ Équité par segment
def fairness_report(y_true, score, group, top_frac: float = 0.1) -> pd.DataFrame:
    """Le modèle traite-t-il les segments de façon comparable ? (C1.7 : enjeux éthiques)

    Scénario métier : on contacte les `top_frac` clients les plus à risque (même seuil pour tous).
    Par segment : volume, churn réel, score moyen, part ciblée, rappel (churners effectivement
    ciblés) et précision du ciblage. Deux indicateurs de synthèse en attributs du DataFrame :
      * ratio_ciblage  = part ciblée min / max (« impact disparate », alerte si < 0,8)
      * ecart_rappel   = rappel max - rappel min (« égalité des chances », alerte si > 0,1)
    Un écart n'est pas forcément une discrimination (le churn réel peut différer) : il se JUSTIFIE.
    """
    d = pd.DataFrame({"y": np.asarray(y_true), "score": np.asarray(score), "group": np.asarray(group)})
    d["cible"] = d["score"] >= np.quantile(d["score"], 1 - top_frac)
    g = d.groupby("group")
    out = pd.DataFrame({
        "n": g.size(),
        "churn_reel": g["y"].mean(),
        "score_moyen": g["score"].mean(),
        "part_ciblee": g["cible"].mean(),
        "rappel": g.apply(lambda x: x.loc[x["y"] == 1, "cible"].mean() if (x["y"] == 1).any() else np.nan),
        "precision_ciblage": g.apply(lambda x: x.loc[x["cible"], "y"].mean() if x["cible"].any() else np.nan),
    }).round(3)
    out.attrs["ratio_ciblage"] = round(float(out["part_ciblee"].min() / out["part_ciblee"].max()), 3)
    out.attrs["ecart_rappel"] = round(float(out["rappel"].max() - out["rappel"].min()), 3)
    return out


def shap_by_group(sv, group, top: int = 8) -> pd.DataFrame:
    """Importance moyenne |SHAP| par segment : le modèle s'appuie-t-il sur les mêmes raisons partout ?"""
    imp = pd.DataFrame(np.abs(sv.values), columns=sv.feature_names)
    imp["group"] = np.asarray(group)
    by = imp.groupby("group").mean().T
    order = by.mean(axis=1).sort_values(ascending=False).index[:top]
    return by.loc[order].round(4)

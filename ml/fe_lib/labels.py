"""Curating des données d'entraînement : définir la cible AU BON MOMENT.

Règle d'or : à la date de snapshot T, on ne connaît que le passé (< T).
  * population : clients inscrits avant T ET actifs (≥ 1 commande payée sur les 90 jours précédents)
  * cible churn : aucune commande payée dans la fenêtre (T, T + horizon]
  * censure : un snapshot dont la fenêtre dépasse la fin des données n'a PAS d'étiquette fiable -> exclu
  * découpage TEMPOREL : on entraîne sur le passé, on valide sur le futur (jamais de split aléatoire)
"""
from __future__ import annotations

import pandas as pd

HORIZON_DAYS = 60   # 30 j confondait « départ » et « simple pause » (cible bruitée)
ACTIVE_LOOKBACK_DAYS = 90


def snapshot_dates(orders: pd.DataFrame, horizon_days: int = HORIZON_DAYS,
                   lookback_days: int = ACTIVE_LOOKBACK_DAYS, freq: str = "MS") -> list[pd.Timestamp]:
    """Snapshots mensuels dont l'historique (lookback) et la cible (horizon) sont observables."""
    first, last = orders["order_ts"].min().normalize(), orders["order_ts"].max().normalize()
    # TODO (TP) : à implémenter — voir l'énoncé du TP
    raise NotImplementedError


def build_labels(orders: pd.DataFrame, customers: pd.DataFrame, snapshots: list[pd.Timestamp],
                 horizon_days: int = HORIZON_DAYS, lookback_days: int = ACTIVE_LOOKBACK_DAYS) -> pd.DataFrame:
    """Une ligne par (client actif, snapshot) avec la cible `churn`."""
    paid = orders[orders["status"] == "paid"][["customer_id", "order_ts"]]
    rows = []
    for t in snapshots:
        # TODO (TP) : à implémenter — voir l'énoncé du TP
        raise NotImplementedError
    return pd.concat(rows, ignore_index=True)


def temporal_split(df: pd.DataFrame, n_valid: int = 1, n_test: int = 2, date_col: str = "snapshot_date"):
    """Train = snapshots anciens, valid = suivant(s), test = plus récents. Retourne 3 DataFrames."""
    dates = sorted(df[date_col].unique())
    train_d, valid_d, test_d = dates[:-(n_valid + n_test)], dates[-(n_valid + n_test):-n_test], dates[-n_test:]
    return (df[df[date_col].isin(train_d)].copy(), df[df[date_col].isin(valid_d)].copy(),
            df[df[date_col].isin(test_d)].copy())


def leakage_report(df: pd.DataFrame, target: str = "churn", top: int = 10, threshold: float = 0.8) -> pd.DataFrame:
    """Détecteur simple de fuite : une colonne qui prédit presque parfaitement la cible est suspecte.

    AUC univariée de chaque colonne (numérique ou catégorielle codée par sa moyenne de cible).
    Une colonne nettement au-dessus des meilleures features métier (> `threshold`) est suspecte :
    vérifier QUAND elle est mesurée. Les valeurs impossibles (durées négatives) sont signalées aussi.
    """
    from sklearn.metrics import roc_auc_score

    out = []
    y = df[target]
    for col in df.columns:
        if col in (target, "customer_id", "snapshot_date"):
            continue
        s = df[col]
        if s.dtype == object or str(s.dtype).startswith(("category", "string", "str")) or s.dtype == bool:
            s = s.astype(str).map(df.groupby(s.astype(str))[target].mean())
        s = pd.to_numeric(s, errors="coerce").fillna(s.median() if hasattr(s, "median") else 0)
        if s.nunique() < 2:
            continue
        auc = roc_auc_score(y, s)
        negative = bool(("days" in col or "jours" in col) and (s < 0).any())
        out.append((col, round(max(auc, 1 - auc), 4), negative))
    rep = pd.DataFrame(out, columns=["feature", "auc_univariee", "duree_negative"]).sort_values(
        "auc_univariee", ascending=False)
    rep["suspect"] = (rep["auc_univariee"] > threshold) | rep["duree_negative"]
    return rep.head(top).reset_index(drop=True)

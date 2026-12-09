"""Feature store Feast : définir une feature une fois, la servir identique à l'entraînement et en production.

  offline store (fichiers Parquet)  -> get_historical_features : jointure POINT-IN-TIME pour l'entraînement
  online store (SQLite)             -> get_online_features : dernière valeur connue, pour l'API de prédiction
  materialize                       -> copie offline -> online

Le dépôt de définitions est dans ml/feature_repo/ (feature_store.yaml + churn_features.py).
"""
from __future__ import annotations

import os
from pathlib import Path

import pandas as pd

from fe_lib import DATA_DIR
from fe_lib.features import CAT_HIGH, CAT_LOW, NUMERIC, TEXT

FEAST_DIR = Path(DATA_DIR) / "feast"
SOURCE = FEAST_DIR / "customer_features.parquet"
REPO = os.getenv("FEAST_REPO", "/workspace/ml/feature_repo")
VIEW = "customer_churn_features"
STRING_COLS = CAT_LOW + CAT_HIGH + [TEXT]


def export_features(df: pd.DataFrame) -> Path:
    """Écrit la source offline : une ligne par (client, snapshot), horodatée au snapshot."""
    FEAST_DIR.mkdir(parents=True, exist_ok=True)
    out = df[["customer_id", "snapshot_date"] + NUMERIC + STRING_COLS].copy()
    out = out.rename(columns={"snapshot_date": "event_timestamp"})
    out["event_timestamp"] = pd.to_datetime(out["event_timestamp"]).dt.tz_localize("UTC")
    out["created_at"] = pd.Timestamp.now(tz="UTC")
    out[NUMERIC] = out[NUMERIC].astype("float64")
    for c in STRING_COLS:
        out[c] = out[c].astype(str)
    out.to_parquet(SOURCE, index=False, coerce_timestamps="us", allow_truncated_timestamps=True)
    return SOURCE


def feature_refs() -> list[str]:
    return [f"{VIEW}:{c}" for c in NUMERIC + STRING_COLS]


def store():
    from feast import FeatureStore

    return FeatureStore(repo_path=REPO)


def historical(entity_df: pd.DataFrame) -> pd.DataFrame:
    """Jeu d'entraînement point-in-time : pour chaque (client, event_timestamp), la valeur valide à cet instant."""
    e = entity_df[["customer_id", "snapshot_date", "churn"]].rename(columns={"snapshot_date": "event_timestamp"})
    e["event_timestamp"] = pd.to_datetime(e["event_timestamp"]).dt.tz_localize("UTC")
    return store().get_historical_features(entity_df=e, features=feature_refs()).to_df()


def online(customer_ids: list[str]) -> pd.DataFrame:
    """Features en ligne (dernière valeur matérialisée) pour une liste de clients."""
    resp = store().get_online_features(features=feature_refs(),
                                       entity_rows=[{"customer_id": c} for c in customer_ids])
    return resp.to_df()

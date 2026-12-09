"""Features POINT-IN-TIME pour le churn : à chaque snapshot T, seul le passé (< T) est utilisé.

Familles (programme du livret) :
  * RFM et indicateurs métier : récence, fréquence, montant, panier moyen, taux de remboursement
  * temporelles : fenêtres glissantes (30/90 j), lags mensuels (m-1, m-2, m-3), tendance, écart-type
  * calendaires : mois du snapshot, part des commandes le week-end / jours fériés, ancienneté,
    récence en jours ouvrés (np.busday_count avec le calendrier des fériés)
  * interactions : ratios, produits, différences
  * texte : nombre d'avis, note moyenne, mots-clés négatifs, dernier avis (TF-IDF dans le pipeline)
  * catégorielles : pays, tranche d'âge, département (moyenne cardinalité), campagne (forte cardinalité)
"""
from __future__ import annotations

import numpy as np
import pandas as pd

from fe_lib.data import FR_HOLIDAYS

HOLIDAYS_D = np.asarray(FR_HOLIDAYS.values, dtype="datetime64[D]")   # pour np.busday_count

NEG_KEYWORDS = {"retard": r"retard", "rembourse": r"rembours", "resilier": r"résili|resili",
                "injoignable": r"injoignable", "derniere_fois": r"dernière fois|derniere fois"}


def _window(df: pd.DataFrame, ts_col: str, t: pd.Timestamp, days: int) -> pd.DataFrame:
    return df[(df[ts_col] < t) & (df[ts_col] >= t - pd.Timedelta(days=days))]


def order_features(orders: pd.DataFrame, labels: pd.DataFrame) -> pd.DataFrame:
    """Une ligne par (customer_id, snapshot_date). Aucune donnée >= snapshot n'est lue."""
    o = orders.drop_duplicates("order_id").copy()            # curating : doublons d'ingestion
    o["is_paid"] = o["status"] == "paid"
    o["is_refund"] = o["status"] == "refunded"
    o["is_weekend"] = o["order_ts"].dt.dayofweek >= 5
    o["is_holiday"] = o["order_ts"].dt.normalize().isin(FR_HOLIDAYS)
    o["paid_amount"] = np.where(o["is_paid"], o["amount"], 0.0)
    feats = []
    for t, pop in labels.groupby("snapshot_date")["customer_id"]:
        hist = o[(o["order_ts"] < t) & o["customer_id"].isin(set(pop))]
        g = hist.groupby("customer_id")
        f = pd.DataFrame(index=pd.Index(pop.unique(), name="customer_id"))
        # TODO (TP) : à implémenter — voir l'énoncé du TP
        raise NotImplementedError
        f["snapshot_date"] = t
        feats.append(f.reset_index())
    out = pd.concat(feats, ignore_index=True)
    fill0 = [c for c in out.columns if c.startswith(("frequency_", "monetary_", "spend_lag_", "holiday_"))]
    out[fill0] = out[fill0].fillna(0)
    return out


def add_derived(df: pd.DataFrame) -> pd.DataFrame:
    """Interactions, tendances, calendrier : calculées à partir des features déjà point-in-time."""
    d = df.copy()
    # TODO (TP) : à implémenter — voir l'énoncé du TP
    raise NotImplementedError
    return d


def review_features(reviews: pd.DataFrame, labels: pd.DataFrame) -> pd.DataFrame:
    """Features textuelles point-in-time (avis publiés avant le snapshot)."""
    r = reviews.copy()
    for k, pat in NEG_KEYWORDS.items():
        r[f"kw_{k}"] = r["text"].str.lower().str.contains(pat, regex=True)
    r["text_len"] = r["text"].str.len()
    feats = []
    for t, pop in labels.groupby("snapshot_date")["customer_id"]:
        h = r[(r["review_ts"] < t) & r["customer_id"].isin(set(pop))]
        w = _window(h, "review_ts", t, 90).groupby("customer_id")
        f = pd.DataFrame(index=pd.Index(pop.unique(), name="customer_id"))
        f["n_reviews_90d"] = w.size()
        f["rating_mean_90d"] = w["rating"].mean()
        f["text_len_mean_90d"] = w["text_len"].mean()
        for k in NEG_KEYWORDS:
            f[f"kw_{k}_90d"] = w[f"kw_{k}"].sum()
        last = h.sort_values("review_ts").groupby("customer_id").last()
        f["last_rating"] = last["rating"]
        f["last_review_text"] = last["text"]
        f["snapshot_date"] = t
        feats.append(f.reset_index())
    out = pd.concat(feats, ignore_index=True)
    cnt = ["n_reviews_90d"] + [f"kw_{k}_90d" for k in NEG_KEYWORDS]
    out[cnt] = out[cnt].fillna(0)
    out["last_review_text"] = out["last_review_text"].fillna("")
    return out


STATIC_CUSTOMER_COLS = ["country", "age_band", "postal_prefix", "acquisition_campaign", "consent_marketing",
                        "signup_date"]


def build_training_table(tables: dict[str, pd.DataFrame], labels: pd.DataFrame,
                         include_leaky: bool = False) -> pd.DataFrame:
    """Assemble la table d'entraînement : cible + features commandes, avis, profil client."""
    c = tables["customers"]
    leaky = ["account_status", "last_contact_reason", "crm_last_order_date"]
    cols = ["customer_id"] + STATIC_CUSTOMER_COLS + (leaky if include_leaky else [])
    df = (labels.merge(order_features(tables["orders"], labels), on=["customer_id", "snapshot_date"], how="left")
                .merge(review_features(tables["reviews"], labels), on=["customer_id", "snapshot_date"], how="left")
                .merge(c[cols], on="customer_id", how="left"))
    df = add_derived(df)
    df["account_age_days"] = (df["snapshot_date"] - df["signup_date"]).dt.days
    df["signup_month_of_year"] = df["signup_date"].dt.month
    if include_leaky:   # ce qu'un analyste pressé calcule à partir du CRM... et qui triche
        df["crm_days_since_last_order"] = (df["snapshot_date"] - df.pop("crm_last_order_date")).dt.days
    return df.drop(columns=["signup_date"])


NUMERIC = ["recency_days", "recency_business_days", "tenure_days", "frequency_30d", "frequency_90d", "monetary_30d", "monetary_90d",
           "refund_rate_90d", "discount_mean_90d", "delay_mean_90d", "delay_max_90d", "n_categories_90d",
           "weekend_share_90d", "holiday_orders_90d", "spend_lag_m1", "spend_lag_m2", "spend_lag_m3",
           "gap_std_days", "gap_last_days", "avg_basket_90d", "frequency_trend", "spend_rolling_mean_3m",
           "spend_rolling_std_3m", "spend_diff_m1_m3", "refund_x_frequency", "recency_over_gap",
           "snapshot_month", "is_q4", "account_age_days", "signup_month_of_year", "n_reviews_90d",
           "rating_mean_90d", "text_len_mean_90d", "last_rating"] + [f"kw_{k}_90d" for k in NEG_KEYWORDS]
CAT_LOW = ["country", "age_band", "preferred_channel", "preferred_payment", "consent_marketing"]
CAT_HIGH = ["acquisition_campaign", "postal_prefix"]
TEXT = "last_review_text"
SKEWED = ["monetary_30d", "monetary_90d", "avg_basket_90d", "spend_lag_m1", "spend_lag_m2", "spend_lag_m3",
          "spend_rolling_mean_3m", "spend_rolling_std_3m", "recency_days", "gap_std_days"]

"""Génération de 12 mois d'historique ShopFlow avec un signal de churn réaliste.

Le module Data engineering produit des commandes sur 30 jours, sans comportement client :
insuffisant pour prédire un départ. Ce générateur simule le cycle de vie de chaque client :

  * un rythme d'achat propre (log-normal) et des préférences (catégorie, canal, paiement)
  * des expériences négatives (retards de livraison, remboursements) qui augmentent le risque de départ
  * une campagne d'acquisition (forte cardinalité : ~600 valeurs) dont certaines amènent des clients volatils
  * une phase de déclin d'activité dans les semaines qui précèdent le départ
  * des avis textuels dont le ton dépend de l'expérience vécue

Pièges volontaires pour le TP de curating :
  * `account_status`, `last_contact_reason` et `crm_last_order_date` sont mesurés À LA DATE
    D'EXTRACTION, pas à celle du snapshot : ils révèlent le futur (fuite de données)
  * quelques commandes en double

    python -m fe_lib.data            -> écrit /opt/data/fe/{customers,orders,reviews}.parquet
"""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np
import pandas as pd

from fe_lib import DATA_DIR, SEED

START = pd.Timestamp("2025-12-01")
END = pd.Timestamp("2026-11-30 23:59:59")
EXTRACTION_DATE = pd.Timestamp("2026-12-01")

COUNTRIES = ["FR"] * 6 + ["BE", "CH", "DE", "ES", "IT", "LU"]
AGE_BANDS = ["18-25", "26-35", "36-45", "46-55", "56-65", "65+"]
CATEGORIES = ["Electronique", "Maison", "Sport", "Beauté", "Livres", "Jardin", "Mode", "Jouets"]
CAT_PRICE = {"Electronique": 180, "Maison": 75, "Sport": 60, "Beauté": 35, "Livres": 18,
             "Jardin": 55, "Mode": 50, "Jouets": 30}
CHANNELS = ["web", "app", "store"]
PAYMENTS = ["card", "paypal", "transfer", "bnpl"]

POSITIVE = ["Livraison rapide, produit conforme, je recommande.", "Très satisfait de la qualité.",
            "Commande parfaite, emballage soigné.", "Rien à redire, service au top.",
            "Bon rapport qualité prix, je reviendrai."]
NEUTRAL = ["Produit correct sans plus.", "Livraison dans les temps, produit moyen.",
           "Conforme à la description.", "Ça fait le travail.", "Service client joignable."]
NEGATIVE = ["Livraison en retard de plusieurs jours, très déçu.", "Produit abîmé, remboursement demandé.",
            "Service client injoignable, je vais résilier.", "Qualité médiocre, je ne recommande pas.",
            "Encore un retard, c'est la dernière fois.", "Remboursement toujours pas reçu, inadmissible.",
            "Frais de port trop chers, je vais voir ailleurs."]

FR_HOLIDAYS = pd.to_datetime([
    "2025-12-25", "2026-01-01", "2026-04-06", "2026-05-01", "2026-05-08", "2026-05-14",
    "2026-05-25", "2026-07-14", "2026-08-15", "2026-11-01", "2026-11-11"])


def generate(n_customers: int = 8000, seed: int = SEED) -> dict[str, pd.DataFrame]:
    rng = np.random.default_rng(seed)

    # ------------------------------------------------------------------ campagnes (forte cardinalité)
    n_campaigns = 600
    campaign_ids = np.array([f"CMP-{i:04d}" for i in range(1, n_campaigns + 1)])
    campaign_pop = 1 / np.arange(1, n_campaigns + 1) ** 0.9           # loi de Zipf : quelques grosses campagnes
    campaign_pop /= campaign_pop.sum()
    campaign_risk = rng.normal(0, 0.6, n_campaigns)                    # trafic de qualité inégale

    # ------------------------------------------------------------------ clients
    cid = np.array([f"C{i:06d}" for i in range(1, n_customers + 1)])
    signup = START - pd.to_timedelta(rng.integers(0, 365, n_customers), unit="D")
    late = rng.random(n_customers) < 0.35                               # 35 % arrivent pendant la période
    signup = np.where(late, START + pd.to_timedelta(rng.integers(0, 270, n_customers), unit="D"), signup)
    signup = pd.to_datetime(signup)
    camp_idx = rng.choice(n_campaigns, n_customers, p=campaign_pop)
    age_band = rng.choice(AGE_BANDS, n_customers, p=[.12, .26, .24, .18, .12, .08])
    customers = pd.DataFrame({
        "customer_id": cid,
        "signup_date": signup.normalize(),
        "country": rng.choice(COUNTRIES, n_customers),
        "age_band": age_band,
        "postal_prefix": rng.integers(1, 96, n_customers).astype(str),
        "acquisition_campaign": campaign_ids[camp_idx],
        "consent_marketing": rng.random(n_customers) < 0.6,
        "preferred_category": rng.choice(CATEGORIES, n_customers),
    })

    base_rate = np.exp(rng.normal(np.log(1.2), 0.55, n_customers))       # commandes / mois
    discount_lover = rng.random(n_customers) < 0.25
    base_hazard = 0.035 + 0.025 * (age_band == "18-25") + 0.04 * np.clip(campaign_risk[camp_idx], 0, None)

    # ------------------------------------------------------------------ simulation jour par semaine
    orders, reviews = [], []
    churn_date = np.full(n_customers, np.datetime64("NaT"), dtype="datetime64[ns]")
    weeks = pd.date_range(START, END, freq="7D")
    for i in range(n_customers):
        frustration = 0.0
        alive = True
        decline_until = None
        for w in weeks:
            if w < customers.at[i, "signup_date"]:
                continue
            if not alive:
                break
            # hasard de départ hebdomadaire : base + frustration accumulée + chasseurs de promo
            hz = (base_hazard[i] + 0.06 * frustration) / 4.3
            if decline_until is None and rng.random() < hz:
                decline_until = w + pd.Timedelta(days=int(rng.integers(21, 56)))   # déclin avant départ
            if decline_until is not None and w >= decline_until:
                alive = False
                churn_date[i] = np.datetime64(decline_until)
                break
            rate = base_rate[i] / 4.3 * (0.35 if decline_until is not None else 1.0)
            rate *= 1.35 if w.month in (11, 12) else 1.0                # saisonnalité
            for _ in range(rng.poisson(rate)):
                ts = w + pd.Timedelta(seconds=int(rng.integers(0, 7 * 86400)))
                if ts > END:
                    continue
                cat = customers.at[i, "preferred_category"] if rng.random() < 0.55 else rng.choice(CATEGORIES)
                qty = int(rng.integers(1, 4))
                amount = round(float(CAT_PRICE[cat] * qty * np.exp(rng.normal(0, 0.45))), 2)
                disc = float(rng.choice([0, 0, 0, 10, 20, 30])) if not discount_lover[i] else float(rng.choice([10, 20, 30, 40]))
                delay = float(max(0, rng.exponential(1.2) + (rng.random() < 0.08) * rng.integers(3, 12)))
                status = "paid"
                if rng.random() < 0.04 + 0.03 * (cat == "Electronique"):
                    status = "refunded"
                elif rng.random() < 0.03:
                    status = "cancelled"
                bad = (delay > 4) + (status == "refunded")
                frustration = frustration * 0.85 + bad
                orders.append((i, ts, cat, qty, amount, disc, rng.choice(CHANNELS, p=[.55, .35, .10]),
                               rng.choice(PAYMENTS, p=[.6, .2, .1, .1]), status, round(delay, 1)))
                if rng.random() < 0.3:                                    # environ 30 % des commandes sont notées
                    if bad:
                        rating, text = int(rng.integers(1, 3)), rng.choice(NEGATIVE)
                    elif decline_until is not None and rng.random() < 0.5:
                        rating, text = int(rng.integers(2, 4)), rng.choice(NEUTRAL + NEGATIVE[-2:])
                    else:
                        rating, text = int(rng.integers(4, 6)), rng.choice(POSITIVE + NEUTRAL[:2])
                    reviews.append((i, ts + pd.Timedelta(days=float(rng.integers(1, 6))), rating, text))

    o = pd.DataFrame(orders, columns=["cidx", "order_ts", "category", "quantity", "amount", "discount_pct",
                                      "channel", "payment_method", "status", "delivery_delay_days"])
    o.insert(0, "order_id", [f"O{k:08d}" for k in range(1, len(o) + 1)])
    o.insert(1, "customer_id", cid[o.pop("cidx").to_numpy()])
    o = o.sort_values("order_ts").reset_index(drop=True)
    dup = o.sample(frac=0.003, random_state=seed)                       # doublons d'ingestion
    o = pd.concat([o, dup]).sort_values("order_ts").reset_index(drop=True)

    r = pd.DataFrame(reviews, columns=["cidx", "review_ts", "rating", "text"])
    r.insert(0, "review_id", [f"R{k:07d}" for k in range(1, len(r) + 1)])
    r.insert(1, "customer_id", cid[r.pop("cidx").to_numpy()])
    r = r[r["review_ts"] <= END].sort_values("review_ts").reset_index(drop=True)

    # ------------------------------------------------------------------ colonnes "fuyantes" (mesurées à l'extraction)
    churned = ~pd.isna(churn_date)
    customers["account_status"] = np.where(churned & (rng.random(n_customers) < 0.7), "closed", "active")
    customers["last_contact_reason"] = np.where(
        churned & (rng.random(n_customers) < 0.6), "demande_resiliation",
        rng.choice(["info_produit", "suivi_commande", "aucun", "aucun"], n_customers))
    # champ CRM courant : date de la dernière commande connue À L'EXTRACTION (contient le futur du snapshot)
    last_order = o.groupby("customer_id")["order_ts"].max()
    customers["crm_last_order_date"] = customers["customer_id"].map(last_order)
    customers["extracted_at"] = EXTRACTION_DATE
    customers = customers.drop(columns=["preferred_category"])
    return {"customers": customers, "orders": o, "reviews": r}


def save(tables: dict[str, pd.DataFrame], out_dir: str = DATA_DIR) -> Path:
    out = Path(out_dir)
    out.mkdir(parents=True, exist_ok=True)
    for name, df in tables.items():
        df.to_parquet(out / f"{name}.parquet", index=False, coerce_timestamps="us",
                      allow_truncated_timestamps=True)
    return out


def load(in_dir: str = DATA_DIR) -> dict[str, pd.DataFrame]:
    p = Path(in_dir)
    if not (p / "orders.parquet").exists():
        print("Données absentes : génération (environ 1 minute)...")
        save(generate(), in_dir)
    return {n: pd.read_parquet(p / f"{n}.parquet") for n in ("customers", "orders", "reviews")}


if __name__ == "__main__":
    n = int(sys.argv[1]) if len(sys.argv) > 1 else 8000
    t = generate(n)
    out = save(t)
    print({k: len(v) for k, v in t.items()}, "->", out)

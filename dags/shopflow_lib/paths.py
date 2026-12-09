"""Organisation du lac de données local (architecture médaillon)."""
from __future__ import annotations

import os
from pathlib import Path

DATA_DIR = Path(os.getenv("DATA_DIR", "/opt/data"))

BRONZE = DATA_DIR / "bronze"   # données brutes, telles que reçues (jamais modifiées)
SILVER = DATA_DIR / "silver"   # données nettoyées, conformes, pseudonymisées
GOLD = DATA_DIR / "gold"       # agrégats prêts pour l'usage métier / IA
REPORTS = DATA_DIR / "reports" # rapports qualité


def bronze_customers(run_date: str) -> Path:
    return BRONZE / "customers" / f"dt={run_date}" / "customers.json"


def bronze_products(run_date: str) -> Path:
    return BRONZE / "products" / f"dt={run_date}" / "products.parquet"


BRONZE_ORDERS = BRONZE / "orders"
SILVER_CUSTOMERS = SILVER / "customers.parquet"
SILVER_PRODUCTS = SILVER / "products.parquet"
SILVER_ORDERS = SILVER / "orders"

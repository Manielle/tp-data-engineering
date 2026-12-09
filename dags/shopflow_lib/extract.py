"""Jour 1 — Collecte multi-sources robuste.

Sources :
  1. API REST "CRM" (OAuth2 client_credentials, pagination, 429/500 simulés)
  2. Base PostgreSQL "shop" (catalogue produits) en extraction INCRÉMENTALE
  3. Fichiers de commandes déposés par un partenaire (générés par Spark, voir jobs/)

Exécution hors Airflow (Jour 1) :
  docker compose exec airflow bash -c "cd /opt/airflow/dags && python -m shopflow_lib.extract customers"
  docker compose exec airflow bash -c "cd /opt/airflow/dags && python -m shopflow_lib.extract products"
"""
from __future__ import annotations

import json
import logging
import os
import random
import sys
import time
from datetime import date
from pathlib import Path

import pandas as pd
import requests

from shopflow_lib import paths

log = logging.getLogger(__name__)


class ApiStats:
    """Compteurs utiles pour la supervision (poussés ensuite vers Prometheus)."""

    def __init__(self) -> None:
        self.calls = 0
        self.retries_429 = 0
        self.retries_5xx = 0
        self.token_refresh = 0

    def as_dict(self) -> dict[str, int]:
        return dict(api_calls=self.calls, api_retries_429=self.retries_429,
                    api_retries_5xx=self.retries_5xx, api_token_refresh=self.token_refresh)


# ----------------------------------------------------------------------------- API
def get_token(session: requests.Session, base_url: str, client_id: str, client_secret: str) -> str:
    """OAuth2 client_credentials : on échange un id/secret contre un jeton court."""
    resp = session.post(f"{base_url}/oauth/token", timeout=10, data={
        "grant_type": "client_credentials", "client_id": client_id, "client_secret": client_secret})
    resp.raise_for_status()
    return resp.json()["access_token"]


def get_with_retry(session: requests.Session, url: str, params: dict, auth: dict,
                   stats: ApiStats, max_retries: int = 6, refresh_token=None) -> dict:
    """GET robuste : backoff exponentiel + jitter, respect de Retry-After, refresh du jeton."""
    refreshed = False          # on ne rafraîchit le jeton qu'une seule fois
    attempt = 0                # nombre de relances déjà effectuées (429 + 5xx + erreurs réseau)
    while True:
        stats.calls += 1
        try:
            resp = session.get(url, params=params, timeout=30,
                               headers={"Authorization": f"Bearer {auth['token']}"})
        except (requests.ConnectionError, requests.Timeout) as exc:
            # Erreur réseau transitoire : même traitement qu'un 5xx
            resp, status = None, None
            err = exc
        else:
            status = resp.status_code

        # --- 200 : succès
        if status == 200:
            return resp.json()

        # --- 401 : jeton expiré -> refresh une fois, puis on réessaie (ne compte pas comme relance)
        if status == 401:
            if refresh_token is None or refreshed:
                resp.raise_for_status()
            log.info("401 sur %s : rafraîchissement du jeton", url)
            auth["token"] = refresh_token()
            stats.token_refresh += 1
            refreshed = True
            continue

        # --- autre 4xx (hors 429) : erreur client, inutile d'insister
        if status is not None and 400 <= status < 500 and status != 429:
            log.error("Erreur client %s sur %s : %s", status, url, resp.text[:200])
            resp.raise_for_status()

        # --- 429 / 5xx / réseau : on relance si le budget le permet
        if attempt >= max_retries:
            if resp is not None:
                resp.raise_for_status()
            raise err
        attempt += 1

        if status == 429:
            stats.retries_429 += 1
            retry_after = resp.headers.get("Retry-After", "1")
            try:
                wait = float(retry_after)
            except ValueError:   # Retry-After peut aussi être une date HTTP : on reste prudent
                wait = 1.0
            log.warning("429 (rate limit) : attente %.1fs (relance %d/%d)", wait, attempt, max_retries)
        else:
            stats.retries_5xx += 1
            # backoff exponentiel 0,5 s, 1 s, 2 s... plafonné à 30 s, + "full jitter"
            base = min(30.0, 0.5 * 2 ** (attempt - 1))
            wait = random.uniform(base / 2, base)
            log.warning("%s sur %s : backoff %.2fs (relance %d/%d)",
                        status or type(err).__name__, url, wait, attempt, max_retries)
        time.sleep(wait)


def fetch_customers(base_url: str, client_id: str, client_secret: str, page_size: int = 500,
                    updated_since: str | None = None) -> tuple[list[dict], ApiStats]:
    """Parcourt toutes les pages de /customers et renvoie (lignes, statistiques)."""
    stats = ApiStats()
    rows: list[dict] = []
    with requests.Session() as session:
        refresh = lambda: get_token(session, base_url, client_id, client_secret)  # noqa: E731
        auth = {"token": refresh()}
        url: str | None = f"{base_url}/customers"
        params: dict = {"page": 1, "page_size": page_size}
        while url is not None:
            # updated_since n'est pas recopié dans `next` par l'API : on le repasse à chaque page
            if updated_since:
                params["updated_since"] = updated_since
            payload = get_with_retry(session, url, params, auth, stats, refresh_token=refresh)
            rows.extend(payload["data"])
            log.info("page %s/%s : %s lignes (cumul %s)", payload.get("page"),
                     payload.get("total_pages"), len(payload["data"]), len(rows))
            nxt = payload.get("next")
            # `next` est un chemin relatif contenant déjà page et page_size
            url = f"{base_url}{nxt}" if nxt else None
            params = {}
    return rows, stats


def save_json(rows: list[dict], path: Path) -> Path:
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    tmp.write_text(json.dumps(rows, ensure_ascii=False))
    tmp.replace(path)
    return path


# ----------------------------------------------------------------------------- Base de données
def extract_products(engine, watermark: str | None) -> pd.DataFrame:
    """Extraction incrémentale : seulement les lignes modifiées depuis le dernier watermark.

    Requête PARAMÉTRÉE (jamais de f-string dans du SQL -> injection SQL).
    """
    from sqlalchemy import text

    cols = "product_id, name, category, unit_price, active, updated_at"
    if watermark is None:
        # Full load
        query = text(f"SELECT {cols} FROM products ORDER BY updated_at, product_id")
        params: dict = {}
    else:
        # Incrémental : valeur passée en paramètre lié, jamais concaténée dans le SQL
        query = text(f"SELECT {cols} FROM products "
                     "WHERE updated_at > CAST(:watermark AS TIMESTAMP) "
                     "ORDER BY updated_at, product_id")
        params = {"watermark": str(watermark)}

    with engine.connect() as conn:
        df = pd.read_sql(query, conn, params=params)
    log.info("%s produits extraits (watermark=%s)", len(df), watermark)
    df["unit_price"] = df["unit_price"].astype(float)
    return df


def save_parquet(df: pd.DataFrame, path: Path) -> Path:
    """Parquet lisible par Spark : timestamps en microsecondes.

    pandas/pyarrow écrivent par défaut des timestamps en NANOsecondes, que Spark
    refuse de lire ("Illegal Parquet type: INT64 (TIMESTAMP(NANOS...))").
    Un "contrat d'interface" entre outils se vérifie, il ne se suppose pas !
    """
    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(".tmp")
    df.to_parquet(tmp, index=False, coerce_timestamps="us", allow_truncated_timestamps=True)
    tmp.replace(path)
    return path


# ----------------------------------------------------------------------------- CLI (Jour 1)
def _main(argv: list[str]) -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s")
    run_date = date.today().isoformat()
    what = argv[1] if len(argv) > 1 else "customers"
    if what == "customers":
        rows, stats = fetch_customers(os.environ["API_BASE_URL"], "shopflow", "s3cr3t-en-variable")
        out = save_json(rows, paths.bronze_customers(run_date))
        print(f"{len(rows)} clients -> {out}\nstats : {stats.as_dict()}")
    elif what == "products":
        from sqlalchemy import create_engine

        df = extract_products(create_engine(os.environ["SOURCE_DB_URL"]), watermark=None)
        out = save_parquet(df, paths.bronze_products(run_date))
        print(f"{len(df)} produits -> {out}")
    else:
        raise SystemExit("usage : python -m shopflow_lib.extract [customers|products]")


if __name__ == "__main__":
    _main(sys.argv)

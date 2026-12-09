"""Prépare ce dont le serveur MLflow a besoin, puis rend la main (idempotent).

  1. attend PostgreSQL, crée l'utilisateur et la base `mlflow` s'ils n'existent pas
     (la base Postgres du module 1 existe déjà : init.sql ne serait pas rejoué)
  2. attend SeaweedFS, crée le bucket `mlflow` s'il n'existe pas
"""
import os
import sys
import time

import boto3
import psycopg2
from botocore.client import Config


def wait(fn, what, timeout=120):
    t0 = time.time()
    while True:
        try:
            return fn()
        except Exception as exc:  # noqa: BLE001
            if time.time() - t0 > timeout:
                sys.exit(f"[init] {what} indisponible : {exc}")
            time.sleep(3)


def init_db():
    conn = psycopg2.connect(host="postgres", user="postgres", password=os.getenv("PG_SUPERPASSWORD", "postgres"),
                            dbname="postgres", connect_timeout=5)
    conn.autocommit = True
    cur = conn.cursor()
    cur.execute("SELECT 1 FROM pg_roles WHERE rolname = 'mlflow'")
    if not cur.fetchone():
        cur.execute("CREATE USER mlflow WITH PASSWORD 'mlflow'")
    cur.execute("SELECT 1 FROM pg_database WHERE datname = 'mlflow'")
    if not cur.fetchone():
        cur.execute("CREATE DATABASE mlflow OWNER mlflow")
    conn.close()
    print("[init] base PostgreSQL 'mlflow' prête")


def init_bucket():
    s3 = boto3.client("s3", endpoint_url=os.environ["MLFLOW_S3_ENDPOINT_URL"],
                      config=Config(signature_version="s3v4", s3={"addressing_style": "path"}))
    names = {b["Name"] for b in s3.list_buckets().get("Buckets", [])}
    if "mlflow" not in names:
        s3.create_bucket(Bucket="mlflow")
    print("[init] bucket SeaweedFS 'mlflow' prêt")


if __name__ == "__main__":
    wait(init_db, "PostgreSQL")
    wait(init_bucket, "SeaweedFS (S3)")

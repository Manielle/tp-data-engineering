"""
### ShopFlow — pipeline quotidien (fil rouge des 3 jours)

```
extract_customers (API) ──► quality_customers ──┐
extract_products  (PG)  ──► quality_products  ──┼──► spark_transform ──► load_dwh
wait_for_orders (sensor) ───────────────────────┘
```

* **Bronze** : données brutes datées (`dt=YYYY-MM-DD`)
* **Silver** : nettoyé, pseudonymisé (RGPD), contrôlé
* **Gold**   : agrégats chargés dans l'entrepôt PostgreSQL `dwh`

Paramètres de déclenchement : profil de ressources Spark + options pédagogiques.
"""
from __future__ import annotations

import json
import logging
import time
from datetime import datetime, timedelta

import pandas as pd
from airflow.exceptions import AirflowFailException
from airflow.providers.apache.spark.operators.spark_submit import SparkSubmitOperator
from airflow.providers.postgres.hooks.postgres import PostgresHook
from airflow.sdk import Param, Variable, dag, get_current_context, task

from shopflow_lib import paths
from shopflow_lib.extract import save_parquet
from shopflow_lib.metrics import push_metrics
from shopflow_lib.spark_conf import BASE_CONF, PROFILES

log = logging.getLogger(__name__)


def run_date() -> str:
    """Date fonctionnelle du run (Airflow 3 : run_after existe toujours, même en manuel)."""
    return get_current_context()["dag_run"].run_after.strftime("%Y-%m-%d")


def templated_profile_conf() -> dict[str, str]:
    """BASE_CONF + une valeur Jinja par clé de profil (résolue avec params.profile)."""
    defaults = {"spark.memory.fraction": "0.6"}
    keys = sorted({k for prof in PROFILES.values() for k in prof})
    return {**BASE_CONF, **{
        k: "{{ PROFILES[params.profile].get('%s', '%s') }}" % (k, defaults.get(k, ""))
        for k in keys}}


def on_dag_done(context) -> None:
    """Callback de fin de run (succès ou échec) : alimente le tableau de bord métier."""
    dr = context.get("dag_run")
    start = getattr(dr, "start_date", None)
    end = getattr(dr, "end_date", None) or datetime.now(start.tzinfo if start else None)
    state = str(getattr(dr, "state", ""))
    push_metrics("shopflow_run", {
        "run_duration_seconds": (end - start).total_seconds() if start else 0,
        "run_success": 1 if state.endswith("success") else 0,
        "last_run_timestamp_seconds": time.time(),
    })


def on_failure(context) -> None:
    """Callback d'échec : un compteur dans Prometheus -> alerte Grafana."""
    ti = context["task_instance"]
    log.error("ÉCHEC %s.%s (essai %s)", ti.dag_id, ti.task_id, ti.try_number)
    push_metrics("shopflow_failures", {"task_failed": 1},
                 grouping={"dag_id": ti.dag_id, "task_id": ti.task_id})


default_args = {
    "owner": "data-eng",
    "retries": 2,
    "retry_delay": timedelta(seconds=20),
    "retry_exponential_backoff": True,      # 20 s, 40 s, 80 s...
    "max_retry_delay": timedelta(minutes=5),
    "execution_timeout": timedelta(minutes=30),
    "on_failure_callback": on_failure,
}


@dag(
    dag_id="shopflow_pipeline",
    schedule="@daily",
    start_date=datetime(2026, 11, 1),
    catchup=False,
    max_active_runs=1,
    default_args=default_args,
    tags=["shopflow", "fil-rouge"],
    doc_md=__doc__,
    user_defined_macros={"PROFILES": PROFILES},
    on_success_callback=on_dag_done,
    on_failure_callback=on_dag_done,
    params={
        "profile": Param("equilibre", enum=list(PROFILES), description="Profil de ressources Spark"),
        # Brief C (FinOps) : cache activé par défaut, -40 % de cœurs-secondes en moyenne (voir README_projet.md)
        "cache": Param(True, type="boolean", description="Mettre en cache le DataFrame enrichi"),
        "no_broadcast": Param(False, type="boolean", description="Désactiver le broadcast join"),
        "hold_ui": Param(30, type="integer", description="Secondes de maintien du Spark UI après le job"),
    },
)
def shopflow_pipeline():

    # ------------------------------------------------------------------ Collecte (Jour 1 -> Jour 2)
    @task
    def extract_customers() -> str:
        from shopflow_lib.extract import fetch_customers, save_json

        t0 = time.time()
        rows, stats = fetch_customers(
            Variable.get("api_base_url"),
            Variable.get("api_client_id"),
            Variable.get("api_client_secret"),          # secret : jamais en dur dans le code
        )
        out = save_json(rows, paths.bronze_customers(run_date()))
        push_metrics("shopflow_extract", {**stats.as_dict(), "rows": len(rows),
                                          "duration_seconds": time.time() - t0},
                     grouping={"source": "api_customers"})
        return str(out)

    @task
    def extract_products() -> str:
        from shopflow_lib.extract import extract_products as _extract, save_parquet

        watermark = Variable.get("products_watermark", default=None)
        engine = PostgresHook(postgres_conn_id="source_db").get_sqlalchemy_engine()
        df = _extract(engine, watermark)
        out = save_parquet(df, paths.bronze_products(run_date()))
        log.info("%s produits extraits (watermark=%s)", len(df), watermark)
        push_metrics("shopflow_extract", {"rows": len(df)}, grouping={"source": "pg_products"})
        return json.dumps({"path": str(out),
                           "new_watermark": str(df["updated_at"].max()) if len(df) else watermark})

    @task.sensor(poke_interval=30, timeout=60 * 60, mode="reschedule")
    def wait_for_orders() -> bool:
        """Attend le dépôt du fichier partenaire."""
        ok = paths.BRONZE_ORDERS.exists() and (paths.BRONZE_ORDERS / "_SUCCESS").exists()
        log.info("Fichier commandes présent : %s", ok)
        return ok

    # ------------------------------------------------------------------ Qualité / RGPD
    @task
    def quality_customers(bronze_path: str) -> str:
        from shopflow_lib import quality as q

        raw = pd.read_json(bronze_path, dtype=False)
        suite = q.audit_customers(raw)
        report_path = suite.save(run_date())
        for r in suite.results:
            push_metrics("shopflow_quality", {"quality_ratio_ok": r.ratio_ok},
                         grouping={"dataset": "customers", "check": f"{r.expectation}__{r.column}"})
        # Seuil bloquant : on accepte des anomalies corrigeables, pas une source cassée
        if not suite.results[0].success or len(raw) < 1000:
            raise AirflowFailException(f"Source clients inexploitable, voir {report_path}")

        silver = q.pseudonymize_customers(q.clean_customers(raw), salt=Variable.get("pseudo_salt"))
        q.check_no_pii(silver)
        save_parquet(silver, paths.SILVER_CUSTOMERS)
        return str(paths.SILVER_CUSTOMERS)

    @task
    def quality_products(extract_result: str) -> str:
        from shopflow_lib import quality as q

        res = json.loads(extract_result)
        df = pd.read_parquet(res["path"])
        if len(df):
            suite = q.audit_products(df)
            suite.save(run_date())
            for r in suite.results:
                push_metrics("shopflow_quality", {"quality_ratio_ok": r.ratio_ok},
                             grouping={"dataset": "products", "check": f"{r.expectation}__{r.column}"})
        merged = q.merge_products(df, paths.SILVER_PRODUCTS)
        save_parquet(merged, paths.SILVER_PRODUCTS)
        if res["new_watermark"]:
            Variable.set("products_watermark", res["new_watermark"])
        return str(paths.SILVER_PRODUCTS)

    # ------------------------------------------------------------------ Transformation Spark (Jour 2)
    spark_transform = SparkSubmitOperator(
        task_id="spark_transform",
        application="/opt/jobs/transform_orders.py",
        conn_id="spark_default",
        name="shopflow-transform",
        # conf est un champ "templated" : chaque clé est résolue au lancement à partir
        # du profil choisi dans le formulaire de déclenchement (params.profile)
        conf=templated_profile_conf(),
        driver_memory="1g",
        application_args=[
            "--run-date", "{{ dag_run.run_after | ds }}",
            "--profile", "{{ params.profile }}",
            "--hold-ui", "{{ params.hold_ui }}",
            "{{ '--cache' if params.cache else '--no-op' }}",
            "{{ '--no-broadcast' if params.no_broadcast else '--no-op' }}",
            "--star",                            # gold en étoile : fact_sales + dimensions
        ],
        pool="spark_pool",                      # voir Admin > Pools (TP3)
        retries=1,
        execution_timeout=timedelta(minutes=45),
    )

    # ------------------------------------------------------------------ Chargement entrepôt
    @task
    def load_dwh() -> dict:
        from shopflow_lib.load import load_gold_tables

        engine = PostgresHook(postgres_conn_id="dwh").get_sqlalchemy_engine()
        loaded = load_gold_tables(engine, paths.GOLD)
        push_metrics("shopflow_load", {f"rows_{t}": n for t, n in loaded.items()})
        return loaded

    @task
    def notify_success(loaded: dict) -> None:
        """TP3 : affiche le nombre de lignes chargées (XCom de load_dwh)."""
        for table, rows in loaded.items():
            log.info("Table %s : %s lignes chargées", table, rows)
        log.info("Chargement terminé : %s lignes dans %s tables", sum(loaded.values()), len(loaded))

    @task(execution_timeout=timedelta(minutes=2))     # simple appel HTTP : 2 min suffisent
    def finops_metrics(loaded: dict) -> dict:
        """Brief C (FinOps) : coût du job Spark de ce run, poussé comme métriques métier.

        Coût = durée du job Spark x cœurs réservés (cœurs-secondes). La durée et les cœurs sont
        ceux que le job Spark vient de publier dans la Pushgateway.
        """
        import requests

        params = get_current_context()["params"]
        variante = "apres" if params["cache"] else "avant"      # optimisation testée : le cache
        groups = requests.get("http://pushgateway:9091/api/v1/metrics", timeout=10).json()["data"]
        spark = next(g for g in groups if g["labels"].get("job") == "shopflow_spark"
                     and g["labels"].get("profile") == params["profile"])

        def value(name: str) -> float:
            return float(spark[f"shopflow_spark_{name}"]["metrics"][0]["value"])

        core_seconds = value("duration_seconds") * value("cores_max")
        rows = loaded.get("fact_sales", 0)
        metrics = {
            "finops_core_seconds": round(core_seconds, 1),
            "finops_core_seconds_per_million_rows": round(core_seconds / (rows / 1e6), 1) if rows else 0,
        }
        push_metrics("shopflow_finops", metrics, grouping={"variante": variante})
        log.info("FinOps (%s) : %s", variante, metrics)
        return metrics

    # ------------------------------------------------------------------ Dépendances
    customers_silver = quality_customers(extract_customers())
    products_silver = quality_products(extract_products())
    orders_ready = wait_for_orders()

    loaded = load_dwh()
    [customers_silver, products_silver, orders_ready] >> spark_transform >> loaded
    notify_success(loaded)
    finops_metrics(loaded)


shopflow_pipeline()

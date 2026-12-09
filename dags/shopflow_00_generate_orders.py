"""DAG utilitaire : génère le fichier de commandes partenaire (à lancer UNE fois en début de TP)."""
from __future__ import annotations

import os
from datetime import datetime

from airflow.providers.apache.spark.operators.spark_submit import SparkSubmitOperator
from airflow.sdk import Param, dag

from shopflow_lib.spark_conf import conf_for


@dag(
    dag_id="shopflow_00_generate_orders",
    schedule=None,                       # déclenchement manuel uniquement
    start_date=datetime(2026, 1, 1),
    catchup=False,
    tags=["shopflow", "setup"],
    params={"rows": Param(int(os.getenv("ORDERS_ROWS", "3000000")), type="integer", minimum=10_000,
                          description="Nombre de commandes à générer")},
    doc_md=__doc__,
)
def generate_orders():
    SparkSubmitOperator(
        task_id="generate_orders",
        application="/opt/jobs/generate_orders.py",
        conn_id="spark_default",
        name="shopflow-generate-orders",
        conf=conf_for("equilibre"),
        driver_memory="1g",
        application_args=["--rows", "{{ params.rows }}", "--output", "/opt/data/bronze/orders"],
        pool="spark_pool",
    )


generate_orders()

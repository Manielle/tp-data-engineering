"""
### TP 4 bis — Contention de ressources : quand deux jobs veulent tout le cluster

**Phase 1 (sans pool)** : `job_a` et `job_b` partent en même temps, chacun
demande `spark.cores.max=4` sur un worker qui n'a que 4 cœurs.
Observez en direct le Spark Master (:8088), Airflow et Grafana.

**Phase 2 (avec pool)** : `job_c` et `job_d` utilisent le pool Airflow `spark_pool`
(1 slot). Comparez avec la phase 1.

Question : quelle phase gaspille le plus de ressources ? Pourquoi ?
"""
from __future__ import annotations

from datetime import datetime

from airflow.providers.apache.spark.operators.spark_submit import SparkSubmitOperator
from airflow.providers.standard.operators.empty import EmptyOperator
from airflow.sdk import dag

from shopflow_lib.spark_conf import conf_for


def spark_job(task_id: str, pool: str | None = None) -> SparkSubmitOperator:
    kwargs = {"pool": pool} if pool else {}
    return SparkSubmitOperator(
        task_id=task_id,
        application="/opt/jobs/transform_orders.py",
        conn_id="spark_default",
        name=f"contention-{task_id}",
        conf=conf_for("gourmand"),
        driver_memory="768m",
        application_args=["--profile", f"contention_{task_id}", "--hold-ui", "10",
                          "--gold", f"/opt/data/lab/contention/{task_id}/gold",
                          "--silver", f"/opt/data/lab/contention/{task_id}/silver"],
        retries=0,
        **kwargs,
    )


@dag(
    dag_id="lab_spark_contention",
    schedule=None,
    start_date=datetime(2026, 1, 1),
    catchup=False,
    tags=["lab", "spark", "ressources"],
    doc_md=__doc__,
)
def lab_spark_contention():
    phase_1 = [spark_job("job_a"), spark_job("job_b")]
    pause = EmptyOperator(task_id="fin_phase_1", trigger_rule="all_done")
    phase_2 = [spark_job("job_c", pool="spark_pool"), spark_job("job_d", pool="spark_pool")]
    phase_1 >> pause >> phase_2


lab_spark_contention()

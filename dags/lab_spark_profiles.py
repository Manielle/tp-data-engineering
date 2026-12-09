"""
### TP 4 — Comparer des profils de ressources Spark

Le MÊME job (`transform_orders.py`) est lancé successivement avec 4 profils.
Pendant l'exécution : observer le Spark UI (http://localhost:4040) et Grafana
(tableau de bord « Spark – Ressources du cluster »).

| profil | cœurs | mémoire / executor | shuffle partitions | AQE |
|---|---|---|---|---|
| sous_dimensionne | 1 | 1g | 200 | non |
| equilibre | 2 x 2 | 1g | 16 | oui |
| trop_de_partitions | 2 x 2 | 1g | 2000 | non |
| memoire_contrainte | 1 x 4 | 512m (fraction 0.3) | 4 | non |

`trigger_rule="all_done"` : un profil qui échoue n'empêche pas les suivants.
Prérequis : avoir exécuté une fois `shopflow_pipeline` (fichiers silver présents).
"""
from __future__ import annotations

from datetime import datetime

from airflow.providers.apache.spark.operators.spark_submit import SparkSubmitOperator
from airflow.sdk import chain, dag

from shopflow_lib.spark_conf import conf_for

ORDER = ["sous_dimensionne", "equilibre", "trop_de_partitions", "memoire_contrainte"]


@dag(
    dag_id="lab_spark_profiles",
    schedule=None,
    start_date=datetime(2026, 1, 1),
    catchup=False,
    tags=["lab", "spark", "ressources"],
    doc_md=__doc__,
)
def lab_spark_profiles():
    tasks = [
        SparkSubmitOperator(
            task_id=f"profil_{name}",
            application="/opt/jobs/transform_orders.py",
            conn_id="spark_default",
            name=f"lab-{name}",
            conf=conf_for(name),
            driver_memory="1g",
            application_args=["--profile", name, "--hold-ui", "20",
                              "--gold", f"/opt/data/lab/{name}/gold",
                              "--silver", f"/opt/data/lab/{name}/silver"],
            trigger_rule="all_done",
            retries=0,
        )
        for name in ORDER
    ]
    chain(*tasks)


lab_spark_profiles()

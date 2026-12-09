"""Brief C : comparer deux profils sur la construction du modèle en étoile."""
from datetime import datetime, timedelta
import json
import logging

from airflow.providers.apache.spark.operators.spark_submit import SparkSubmitOperator
from airflow.sdk import dag, get_current_context, task

from shopflow_lib import paths
from shopflow_lib.metrics import push_metrics
from shopflow_lib.spark_conf import conf_for

log = logging.getLogger(__name__)
ROOT = str(paths.DATA_DIR / "finops" / "{{ dag_run.run_after | ts_nodash }}")
PROFILES = {"avant": "sous_dimensionne", "apres": "equilibre"}


def build_star(label):
    profile = PROFILES[label]
    directory = f"{ROOT}/{label}"
    return SparkSubmitOperator(
        task_id=f"etoile_{label}", application="/opt/jobs/transform_orders.py",
        conn_id="spark_default", name=f"finops-{label}", pool="spark_pool",
        conf=conf_for(profile), driver_memory="1g",
        application_args=[
            "--profile", profile, "--star", "--gold", f"{directory}/gold",
            "--silver", f"{directory}/silver", "--finops-report", f"{directory}/mesure.json",
        ],
    )


@dag(schedule=None, start_date=datetime(2026, 12, 1), catchup=False, max_active_runs=1,
     default_args={"retries": 1, "retry_delay": timedelta(seconds=30),
                   "execution_timeout": timedelta(minutes=75)}, tags=["shopflow", "finops"])
def shopflow_finops():
    @task
    def controler_et_publier():
        import pandas as pd
        from pandas.testing import assert_frame_equal

        stamp = get_current_context()["dag_run"].run_after.strftime("%Y%m%dT%H%M%S")
        root = paths.DATA_DIR / "finops" / stamp
        reports = {phase: json.loads((root / phase / "mesure.json").read_text(encoding="utf-8"))
                   for phase in PROFILES}
        before, after = reports["avant"], reports["apres"]
        keys = {"fact_sales": "order_id", "dim_date": "date_key", "dim_customer": "customer_key",
                "dim_product": "product_key", "dim_channel": "channel_key"}
        # Je compare les données dans l'ordre de leur clé, indépendamment du nombre de fichiers.
        for table, key in keys.items():
            frames = [pd.read_parquet(root / phase / "gold" / table) for phase in PROFILES]
            for frame in frames:
                if frame.empty or frame[key].isna().any() or frame[key].duplicated().any():
                    raise ValueError(f"{table} : clé vide, manquante ou dupliquée")
            assert_frame_equal(
                *(frame.sort_values(key).reset_index(drop=True) for frame in frames),
                check_exact=True,
            )
        if any(before[key] != after[key] for key in ("rows_read", "rows_valid")):
            raise ValueError("Volumes lus ou valides différents")

        baseline = before["duration_seconds"] * before["cores"]
        optimized = after["duration_seconds"] * after["cores"]
        gain = 100 * (baseline - optimized) / baseline
        values = {"finops_cost_before_core_seconds": baseline,
                  "finops_cost_after_core_seconds": optimized,
                  "finops_reduction_percent": gain,
                  "finops_rows_valid": after["rows_valid"]}
        log.info("Benchmark FinOps : %s", values)
        push_metrics("shopflow_finops", values)
        return values

    build_star("avant") >> build_star("apres") >> controler_et_publier()


shopflow_finops()

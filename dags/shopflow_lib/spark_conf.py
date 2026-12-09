"""Configuration Spark partagée par les DAG + profils de ressources du TP 4.

Les profils s'adaptent à la capacité du worker déclarée dans .env
(SPARK_WORKER_CORES / SPARK_WORKER_MEMORY) :
  * mode standard : 4 cœurs / 3 Go
  * mode allégé   : 2 cœurs / 2 Go  (docker compose --env-file .env.light up -d)
Un profil ne demande jamais plus que ce que le worker peut offrir, sinon
l'application resterait bloquée en WAITING (sauf volontairement, TP contention).
"""
from __future__ import annotations

import os


def _mem_mb(value: str) -> int:
    v = value.strip().lower()
    return int(float(v[:-1]) * 1024) if v.endswith("g") else int(float(v.rstrip("m")))


W_CORES = max(1, int(os.getenv("SPARK_WORKER_CORES", "4")))
W_MEM_MB = _mem_mb(os.getenv("SPARK_WORKER_MEMORY", "3g"))

# Taille "normale" d'un executor : 2 cœurs / 1 Go en standard, 1 cœur / 768 Mo en mode allégé
EXEC_CORES = 2 if W_CORES >= 4 else 1
EXEC_MEM = "1g" if W_MEM_MB >= 3072 else "768m"

# Configuration commune : réseau driver<->executors, métriques Prometheus, écriture idempotente
BASE_CONF: dict[str, str] = {
    # Le driver tourne dans le conteneur "airflow" (mode client) : les executors doivent le joindre
    "spark.driver.host": "airflow",
    "spark.driver.bindAddress": "0.0.0.0",
    # Métriques : /metrics/prometheus (driver) et /metrics/executors/prometheus (executors)
    "spark.ui.prometheus.enabled": "true",
    "spark.metrics.namespace": "shopflow",
    "spark.metrics.conf.*.sink.prometheusServlet.class": "org.apache.spark.metrics.sink.PrometheusServlet",
    "spark.metrics.conf.*.sink.prometheusServlet.path": "/metrics/prometheus",
    "spark.metrics.conf.*.source.jvm.class": "org.apache.spark.metrics.source.JvmSource",
    # Journal d'événements -> Spark History Server (:18080) : analyser un job APRÈS sa fin
    "spark.eventLog.enabled": "true",
    "spark.eventLog.dir": "file:///opt/data/spark-events",
    # Réécrire une partition = remplacer CETTE partition seulement (idempotence)
    "spark.sql.sources.partitionOverwriteMode": "dynamic",
}

# Profils de ressources comparés dans le TP 4 (lab_spark_profiles)
PROFILES: dict[str, dict[str, str]] = {
    "sous_dimensionne": {
        "spark.executor.cores": "1", "spark.executor.memory": EXEC_MEM, "spark.cores.max": "1",
        "spark.sql.shuffle.partitions": "200", "spark.sql.adaptive.enabled": "false",
    },
    "equilibre": {
        "spark.executor.cores": str(EXEC_CORES), "spark.executor.memory": EXEC_MEM,
        "spark.cores.max": str(W_CORES),
        "spark.sql.shuffle.partitions": str(4 * W_CORES), "spark.sql.adaptive.enabled": "true",
    },
    "trop_de_partitions": {
        "spark.executor.cores": str(EXEC_CORES), "spark.executor.memory": EXEC_MEM,
        "spark.cores.max": str(W_CORES),
        "spark.sql.shuffle.partitions": "2000", "spark.sql.adaptive.enabled": "false",
    },
    "memoire_contrainte": {
        "spark.executor.cores": str(W_CORES), "spark.executor.memory": "512m",
        "spark.cores.max": str(W_CORES), "spark.memory.fraction": "0.3",
        "spark.sql.shuffle.partitions": str(W_CORES), "spark.sql.adaptive.enabled": "false",
    },
    # Prend tout le cluster : utilisé pour le TP "contention"
    "gourmand": {
        "spark.executor.cores": str(EXEC_CORES), "spark.executor.memory": EXEC_MEM,
        "spark.cores.max": str(W_CORES),
        "spark.sql.shuffle.partitions": str(4 * W_CORES), "spark.sql.adaptive.enabled": "true",
    },
}


def conf_for(profile: str) -> dict[str, str]:
    return {**BASE_CONF, **PROFILES[profile]}


if __name__ == "__main__":  # aide-mémoire : python -m shopflow_lib.spark_conf
    print(f"Worker : {W_CORES} cœurs / {W_MEM_MB} Mo")
    for name, prof in PROFILES.items():
        print(f"{name:20s} {prof}")

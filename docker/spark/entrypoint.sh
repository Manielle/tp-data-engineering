#!/usr/bin/env bash
# Démarre un master ou un worker Spark standalone au premier plan.
set -euo pipefail

role="${1:-}"
case "$role" in
  master)
    exec "$SPARK_HOME/bin/spark-class" org.apache.spark.deploy.master.Master \
      --host spark-master --port 7077 --webui-port 8080
    ;;
  worker)
    exec "$SPARK_HOME/bin/spark-class" org.apache.spark.deploy.worker.Worker \
      --webui-port 8081 \
      --cores "${SPARK_WORKER_CORES:-4}" \
      --memory "${SPARK_WORKER_MEMORY:-3g}" \
      "${SPARK_MASTER_URL:-spark://spark-master:7077}"
    ;;
  history)
    # Spark History Server : rejoue les journaux d'événements des jobs TERMINÉS
    mkdir -p /opt/data/spark-events
    export SPARK_HISTORY_OPTS="-Dspark.history.fs.logDirectory=file:///opt/data/spark-events -Dspark.history.fs.update.interval=10s"
    exec "$SPARK_HOME/bin/spark-class" org.apache.spark.deploy.history.HistoryServer
    ;;
  *)
    exec "$@"
    ;;
esac

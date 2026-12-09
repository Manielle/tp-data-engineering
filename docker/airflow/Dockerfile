# Image Airflow + client Spark (le driver Spark tourne ici en mode "client")
# Python et PySpark DOIVENT être identiques à l'image Spark (sinon erreur
# "Python in worker has different version than that in driver").
ARG AIRFLOW_VERSION=3.3.2
FROM apache/airflow:${AIRFLOW_VERSION}-python3.12

ARG AIRFLOW_VERSION
ARG PYSPARK_VERSION=4.1.2

USER root
# Java est requis par spark-submit. default-jre-headless = Java 17 (bookworm) ou 21 (trixie),
# deux versions supportées par Spark 4.x.
RUN apt-get update \
 && apt-get install -y --no-install-recommends default-jre-headless procps curl \
 && rm -rf /var/lib/apt/lists/* \
 && ln -s "$(dirname "$(dirname "$(readlink -f "$(command -v java)")")")" /opt/java
ENV JAVA_HOME=/opt/java

USER airflow
COPY requirements.txt /tmp/requirements.txt
# On ré-épingle la version d'Airflow pour qu'aucune dépendance ne la fasse bouger
RUN pip install --no-cache-dir \
      "apache-airflow==${AIRFLOW_VERSION}" \
      "pyspark==${PYSPARK_VERSION}" \
      -r /tmp/requirements.txt

# Contrôles à la construction : client Spark (Java + spark-submit), provider, DogStatsD
RUN spark-submit --version \
 && python -c "import airflow.providers.apache.spark, datadog, prometheus_client; print('deps OK')"

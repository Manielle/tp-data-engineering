# Image Spark standalone construite à partir du paquet pip "pyspark" :
# il embarque les jars et bin/spark-class, ce qui garantit EXACTEMENT
# la même version de Spark et de Python que le driver (image Airflow).
FROM python:3.12-slim-bookworm

ARG PYSPARK_VERSION=4.1.2

RUN apt-get update \
 && apt-get install -y --no-install-recommends default-jre-headless procps curl \
 && rm -rf /var/lib/apt/lists/* \
 && ln -s "$(dirname "$(dirname "$(readlink -f "$(command -v java)")")")" /opt/java

RUN pip install --no-cache-dir "pyspark==${PYSPARK_VERSION}" pandas pyarrow prometheus-client

# Même UID que l'utilisateur "airflow" (50000) : les fichiers écrits dans ./data
# par les executors restent lisibles/modifiables par le driver.
RUN useradd -u 50000 -g 0 -m -d /home/spark spark \
 && mkdir -p /tmp/spark-work /tmp/spark-local \
 && chown -R 50000:0 /tmp/spark-work /tmp/spark-local

ENV JAVA_HOME=/opt/java \
    SPARK_HOME=/usr/local/lib/python3.12/site-packages/pyspark \
    SPARK_WORKER_DIR=/tmp/spark-work \
    SPARK_LOCAL_DIRS=/tmp/spark-local \
    SPARK_NO_DAEMONIZE=true \
    PYSPARK_PYTHON=python3

# Contrôle à la construction : échoue tout de suite (et pas en cours) si Java ou
# les scripts Spark du paquet pip sont absents
RUN java -version \
 && test -x "$SPARK_HOME/bin/spark-class" \
 && test -d "$SPARK_HOME/jars" \
 && python -c "import pyspark; print('pyspark', pyspark.__version__)"

COPY entrypoint.sh /entrypoint.sh
RUN chmod 755 /entrypoint.sh

USER spark
WORKDIR /home/spark
ENTRYPOINT ["/entrypoint.sh"]

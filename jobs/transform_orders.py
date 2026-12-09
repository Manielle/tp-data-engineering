"""Job Spark du pipeline ShopFlow : bronze -> silver -> gold.

Lancé par Airflow (SparkSubmitOperator) avec un PROFIL de ressources.
Chaque étape porte une description lisible dans le Spark UI (onglet Jobs).

Options pédagogiques (TP 4 — gestion des ressources) :
  --no-broadcast   désactive le broadcast join  -> shuffle des deux côtés
  --python-udf     calcule le montant via une UDF Python -> sérialisation JVM <-> Python
  --cache          met en cache le DataFrame enrichi (réutilisé 4 fois)
  --hold-ui N      garde l'application vivante N s pour consulter le Spark UI / laisser Prometheus scraper
  --star           écrit aussi le modèle en étoile de la gold (fact_sales + 4 dimensions).
                   Activé par shopflow_pipeline, PAS par les DAG de laboratoire : les mesures
                   du TP 4 restent comparables d'un profil à l'autre.
"""
import argparse
import json
import os
import sys
import time
from pathlib import Path

from pyspark import StorageLevel
from pyspark.sql import SparkSession
from pyspark.sql import Window
from pyspark.sql import functions as F
from pyspark.sql.types import DoubleType, IntegerType, StringType, StructField, StructType

# Schéma explicite : évite un passage complet sur les données (inferSchema) et fige le contrat
ORDER_SCHEMA = StructType([
    StructField("order_id", StringType()),
    StructField("order_ts", StringType()),
    StructField("customer_id", StringType()),
    StructField("product_id", StringType()),
    StructField("quantity", IntegerType()),
    StructField("channel", StringType()),
    StructField("payment_method", StringType()),
    StructField("status", StringType()),
])


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--orders", default="/opt/data/bronze/orders")
    p.add_argument("--customers", default="/opt/data/silver/customers.parquet")
    p.add_argument("--products", default="/opt/data/silver/products.parquet")
    p.add_argument("--silver", default="/opt/data/silver/orders")
    p.add_argument("--gold", default="/opt/data/gold")
    p.add_argument("--run-date", default=None)
    p.add_argument("--profile", default="custom")
    p.add_argument("--no-broadcast", action="store_true")
    p.add_argument("--python-udf", action="store_true")
    p.add_argument("--cache", action="store_true")
    p.add_argument("--hold-ui", type=int, default=0)
    p.add_argument("--star", action="store_true")
    p.add_argument("--finops-report", type=Path)
    p.add_argument("--no-op", action="store_true", help=argparse.SUPPRESS)  # option vide (templating)
    return p.parse_args()


def push(profile: str, values: dict) -> None:
    """Pousse les métriques du job vers la Pushgateway (sans jamais faire échouer le job)."""
    try:
        from prometheus_client import CollectorRegistry, Gauge, push_to_gateway

        reg = CollectorRegistry()
        for k, v in values.items():
            Gauge(f"shopflow_spark_{k}", f"Job Spark transform : {k}", registry=reg).set(float(v))
        push_to_gateway(os.getenv("PUSHGATEWAY_URL", "pushgateway:9091"), job="shopflow_spark",
                        registry=reg, grouping_key={"profile": profile}, timeout=5)
    except Exception as exc:  # noqa: BLE001
        print(f"[WARN] Pushgateway indisponible : {exc}", file=sys.stderr)


def surrogate(df, natural_key: str, key_name: str):
    """Clé de substitution entière, stable tant que l'ordre des clés naturelles ne change pas.

    row_number() sans partitionBy ramène tout dans UNE partition : acceptable pour une petite
    dimension, à proscrire sur une table de faits. En production : séquence de l'entrepôt,
    ou clé hachée (xxhash64) qui ne dépend pas de l'ordre de chargement.
    """
    return df.withColumn(key_name, F.row_number().over(Window.orderBy(natural_key)).cast("int"))


def write_star(spark, sc, enriched, customers_all, a) -> None:
    """Gold en étoile : une table de faits au grain « ligne de commande » + 4 dimensions.

    - dim_date      : calendrier (clé AAAAMMJJ, lisible et triable)
    - dim_customer  : pays, tranche d'âge, mois d'inscription, consentement
    - dim_product   : nom, catégorie, prix courant
    - dim_channel   : dimension « fourre-tout » (junk) canal × moyen de paiement
    - fact_sales    : order_id (dimension dégénérée), clés étrangères, mesures additives
    """
    gold = a.gold
    sc.setJobDescription("5d. Gold étoile : dimensions")
    dim_date = (enriched.select("order_date").distinct()
                .select(F.date_format("order_date", "yyyyMMdd").cast("int").alias("date_key"),
                        F.col("order_date").alias("date"),
                        F.year("order_date").alias("year"),
                        F.quarter("order_date").alias("quarter"),
                        F.month("order_date").alias("month"),
                        F.weekofyear("order_date").alias("iso_week"),
                        F.dayofweek("order_date").alias("day_of_week"),          # 1 = dimanche
                        F.dayofweek("order_date").isin(1, 7).alias("is_weekend")))
    cust_cols = [c for c in ("customer_id", "country", "age_band", "signup_month", "consent_marketing") if c in customers_all.columns]
    dim_customer = surrogate(customers_all.select(*cust_cols).dropDuplicates(["customer_id"]),
                             "customer_id", "customer_key")
    unknown = spark.createDataFrame([(-1, "INCONNU", "INCONNU", "inconnu")],
                                    "customer_key int, customer_id string, country string, age_band string")
    dim_customer = dim_customer.unionByName(unknown, allowMissingColumns=True)
    prod_cols = [c for c in ("product_id", "name", "category", "unit_price") if c in spark.read.parquet(a.products).columns]
    dim_product = surrogate(spark.read.parquet(a.products).select(*prod_cols)
                            .withColumnRenamed("unit_price", "current_unit_price"),
                            "product_id", "product_key")
    dim_channel = surrogate(enriched.select("channel", "payment_method").distinct()
                            .withColumn("channel_id", F.concat_ws("|", "channel", "payment_method")),
                            "channel_id", "channel_key").drop("channel_id")

    sc.setJobDescription("5e. Gold étoile : table de faits (jointures sur petites dimensions -> broadcast)")
    fact = (enriched
            .join(F.broadcast(dim_customer.select("customer_id", "customer_key")), "customer_id", "left")
            .join(F.broadcast(dim_product.select("product_id", "product_key")), "product_id", "left")
            .join(F.broadcast(dim_channel), ["channel", "payment_method"], "left")
            .select("order_id",
                    F.date_format("order_date", "yyyyMMdd").cast("int").alias("date_key"),
                    F.coalesce("customer_key", F.lit(-1)).alias("customer_key"),
                    "product_key", "channel_key", "status",
                    "quantity", "unit_price", "amount"))

    for name, df in (("dim_date", dim_date), ("dim_customer", dim_customer),
                     ("dim_product", dim_product), ("dim_channel", dim_channel)):
        df.coalesce(1).write.mode("overwrite").parquet(f"{gold}/{name}")
    fact.write.mode("overwrite").parquet(f"{gold}/fact_sales")


def main():
    a = parse_args()
    t0 = time.time()
    spark = SparkSession.builder.appName(f"shopflow-transform-{a.profile}").getOrCreate()
    sc = spark.sparkContext
    conf = spark.conf          # configuration SQL (modifiable à chaud)
    sconf = sc.getConf()       # configuration de l'application (figée au lancement)

    # ------------------------------------------------------------------ 1. Lecture
    sc.setJobDescription("1. Lecture bronze (CSV, schéma explicite)")
    raw = spark.read.option("header", True).schema(ORDER_SCHEMA).csv(a.orders)

    # ------------------------------------------------------------------ 2. Nettoyage
    orders = (
        raw.filter(F.col("customer_id").isNotNull() & F.col("product_id").isNotNull())
           .filter(F.col("quantity") > 0)
           .withColumn("order_ts", F.to_timestamp("order_ts"))
           .withColumn("order_date", F.to_date("order_ts"))
           .dropDuplicates(["order_id"])           # <- shuffle n°1
    )
    products = (spark.read.parquet(a.products)
                .select("product_id", "category", F.col("unit_price").cast("double"))
                .filter(F.col("unit_price") > 0))
    customers_all = spark.read.parquet(a.customers)
    customers = customers_all.select("customer_id", "country", "age_band")

    # ------------------------------------------------------------------ 3. Jointures
    if a.no_broadcast:
        # force un sort-merge join : shuffle des deux côtés, et la clé C000042 (15 %)
        # se retrouve dans UNE seule partition -> tâche "traînarde" (data skew)
        conf.set("spark.sql.autoBroadcastJoinThreshold", "-1")
    else:
        products = F.broadcast(products)                          # petite table copiée sur chaque executor
        customers = F.broadcast(customers)

    enriched = (orders.join(products, "product_id", "inner")
                      .join(customers, "customer_id", "left")
                      .fillna({"country": "INCONNU", "age_band": "inconnu"}))

    if a.python_udf:
        @F.udf(returnType=DoubleType())
        def amount_udf(q, p):
            return float(q) * float(p) if q is not None and p is not None else None
        enriched = enriched.withColumn("amount", amount_udf("quantity", "unit_price"))
    else:
        enriched = enriched.withColumn("amount", F.round(F.col("quantity") * F.col("unit_price"), 2))

    if a.cache:
        enriched = enriched.persist(StorageLevel.MEMORY_AND_DISK)

    # ------------------------------------------------------------------ 4. Silver (partitionné par jour)
    sc.setJobDescription("4. Écriture silver/orders (partitionBy order_date)")
    (enriched.repartition("order_date")
             .write.mode("overwrite").partitionBy("order_date").parquet(a.silver))

    # ------------------------------------------------------------------ 5. Gold
    paid = enriched.filter(F.col("status") == "paid")

    sc.setJobDescription("5a. Gold : chiffre d'affaires quotidien par pays et catégorie")
    (paid.groupBy("order_date", "country", "category")
         .agg(F.round(F.sum("amount"), 2).alias("revenue"),
              F.count("*").alias("orders"),
              F.sum("quantity").alias("units"))
         .write.mode("overwrite").parquet(f"{a.gold}/daily_revenue"))

    sc.setJobDescription("5b. Gold : valeur client par customer_id (client C000042 = 15 % des lignes)")
    (paid.groupBy("customer_id", "country", "age_band")
         .agg(F.round(F.sum("amount"), 2).alias("total_spent"),
              F.count("*").alias("orders"),
              F.max("order_date").alias("last_order_date"))
         .write.mode("overwrite").parquet(f"{a.gold}/customer_value"))

    sc.setJobDescription("5c. Gold : mix canaux / moyens de paiement")
    (enriched.groupBy("order_date", "channel", "payment_method", "status")
             .agg(F.count("*").alias("orders"), F.round(F.sum("amount"), 2).alias("amount"))
             .write.mode("overwrite").parquet(f"{a.gold}/channel_mix"))

    # ------------------------------------------------------------------ 5d. Modèle en étoile
    if a.star:
        write_star(spark, sc, enriched, customers_all, a)

    # ------------------------------------------------------------------ 6. Contrôles & métriques
    sc.setJobDescription("6. Comptages de contrôle (actions = jobs supplémentaires !)")
    rows_read = raw.count()
    rows_valid = enriched.count()
    duration = time.time() - t0
    if a.finops_report:
        # Le rapport reste associé à cette exécution, même si Prometheus est indisponible.
        a.finops_report.parent.mkdir(parents=True, exist_ok=True)
        tmp = a.finops_report.with_suffix(".tmp")
        tmp.write_text(json.dumps({
            "duration_seconds": duration, "cores": int(conf.get("spark.cores.max")),
            "rows_read": rows_read, "rows_valid": rows_valid,
        }), encoding="utf-8")
        tmp.replace(a.finops_report)

    def mb(value: str) -> float:
        v = value.lower()
        return float(v[:-1]) * 1024 if v.endswith("g") else float(v.rstrip("m"))

    # ---- FinOps (brief C, version Glécia) : coût du job en ressources RÉSERVÉES
    cores_max = int(sconf.get("spark.cores.max", "0"))
    executor_cores = int(sconf.get("spark.executor.cores", "1"))
    n_executors = max(1, cores_max // max(1, executor_cores))
    core_seconds = cores_max * duration                                                    # cœurs × secondes
    memory_gb_seconds = n_executors * mb(sconf.get("spark.executor.memory", "1g")) / 1024 * duration

    metric_profile = f"finops_{a.profile}" if a.finops_report else a.profile
    push(metric_profile, {
        "core_seconds": core_seconds,
        "memory_gb_seconds": memory_gb_seconds,
        "rows_per_core_second": rows_valid / core_seconds if core_seconds else 0,
        "executors": n_executors,
        "duration_seconds": duration,
        "rows_read": rows_read,
        "rows_valid": rows_valid,
        "rows_rejected": rows_read - rows_valid,
        "shuffle_partitions": int(conf.get("spark.sql.shuffle.partitions")),
        "executor_memory_mb": mb(sconf.get("spark.executor.memory", "1g")),
        "executor_cores": int(sconf.get("spark.executor.cores", "1")),
        "cores_max": int(sconf.get("spark.cores.max", "0")),
        "last_success_timestamp_seconds": time.time(),
    })
    print(f"[{a.profile}] lus={rows_read:,} valides={rows_valid:,} durée={duration:.1f}s")

    if a.hold_ui:
        print(f"Spark UI disponible encore {a.hold_ui}s sur :4040")
        time.sleep(a.hold_ui)
    spark.stop()


if __name__ == "__main__":
    main()

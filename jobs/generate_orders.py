"""Génère le fichier de commandes "partenaire" (bronze) avec Spark.

Volume paramétrable, données volontairement imparfaites :
  * client "baleine" C000042 qui concentre --skew % des commandes (data skew)
  * produits populaires (loi de puissance)
  * ~1 % de lignes sales : client manquant, quantité négative, doublons

  spark-submit jobs/generate_orders.py --rows 3000000 --output /opt/data/bronze/orders
"""
import argparse
from datetime import datetime, timedelta

from pyspark.sql import SparkSession
from pyspark.sql import functions as F


def parse_args():
    p = argparse.ArgumentParser()
    p.add_argument("--rows", type=int, default=3_000_000)
    p.add_argument("--days", type=int, default=30)
    p.add_argument("--end-date", default="2026-11-30")
    p.add_argument("--customers", type=int, default=20_000)
    p.add_argument("--products", type=int, default=500)
    p.add_argument("--skew", type=float, default=0.15)
    p.add_argument("--dirty-rate", type=float, default=0.01)
    p.add_argument("--files", type=int, default=24)
    p.add_argument("--output", default="/opt/data/bronze/orders")
    return p.parse_args()


def main():
    a = parse_args()
    spark = SparkSession.builder.appName("shopflow-generate-orders").getOrCreate()
    spark.sparkContext.setJobDescription(f"Génération de {a.rows:,} commandes")

    start = datetime.fromisoformat(a.end_date) - timedelta(days=a.days)
    start_epoch = int(start.timestamp())
    dirty = a.dirty_rate / 3

    df = (
        spark.range(a.rows).withColumnRenamed("id", "n")
        .withColumn("r_cust", F.rand(1)).withColumn("r_cust2", F.rand(2))
        .withColumn("r_prod", F.rand(3)).withColumn("r_qty", F.rand(4))
        .withColumn("r_ts", F.rand(5)).withColumn("r_dirty", F.rand(6))
        .withColumn("r_misc", F.rand(7))
        .select(
            F.concat(F.lit("O"), F.lpad(F.col("n").cast("string"), 10, "0")).alias("order_id"),
            F.from_unixtime(F.lit(start_epoch) + (F.col("r_ts") * a.days * 86400).cast("long"))
             .alias("order_ts"),
            F.when(F.col("r_dirty") < dirty, F.lit(None))
             .when(F.col("r_cust") < a.skew, F.lit("C000042"))
             .otherwise(F.concat(F.lit("C"), F.lpad(
                 (F.floor(F.col("r_cust2") * a.customers) + 1).cast("string"), 6, "0")))
             .alias("customer_id"),
            F.concat(F.lit("P"), F.lpad(
                (F.floor(F.pow(F.col("r_prod"), 2) * a.products) + 1).cast("string"), 4, "0"))
             .alias("product_id"),
            F.when((F.col("r_dirty") >= dirty) & (F.col("r_dirty") < 2 * dirty), F.lit(-1))
             .otherwise(F.floor(F.col("r_qty") * 5) + 1).cast("int").alias("quantity"),
            F.element_at(F.array(F.lit("web"), F.lit("web"), F.lit("app"), F.lit("store")),
                         (F.floor(F.col("r_misc") * 4) + 1).cast("int")).alias("channel"),
            F.element_at(F.array(F.lit("card"), F.lit("card"), F.lit("paypal"), F.lit("transfer")),
                         (F.floor(F.col("r_qty") * 4) + 1).cast("int")).alias("payment_method"),
            F.when(F.col("r_misc") < 0.90, "paid").when(F.col("r_misc") < 0.96, "cancelled")
             .otherwise("refunded").alias("status"),
            F.col("r_dirty"),
        )
    )
    # Doublons exacts (renvoi d'une partie des lignes par le partenaire)
    dups = df.filter((F.col("r_dirty") >= 2 * dirty) & (F.col("r_dirty") < 3 * dirty))
    out = df.unionByName(dups).drop("r_dirty")

    (out.repartition(a.files)
        .write.mode("overwrite").option("header", True)
        .csv(a.output))
    print(f"OK : commandes écrites dans {a.output}")
    spark.stop()


if __name__ == "__main__":
    main()

from common import DATA_DIR, get_spark, BRONZE_DIR
from pyspark.sql import functions as F
import time

PAYMENT_FILE_NAME = "payments.parquet"
MANDATE_FILE_NAME = "mandates.parquet"

# 1. Create a local SparkSession
spark = get_spark("task4")

df_payments = spark.read.parquet(f"{BRONZE_DIR}")
df_mandates = spark.read.parquet(f"{DATA_DIR}/{MANDATE_FILE_NAME}")



# 3. Inspect schema and rows
df_payments.printSchema()
df_mandates.printSchema()

# 1.Full join with grouping partitioned condition 
spark.sparkContext.setJobDescription("Test partitioned payments in join")
#DataFrame API
monthly_merchant_metrics = (
    df_payments.alias("p")
    # Optional: filter only successful/settled payments if needed
    .filter(F.col("charge_month") >= "2026-02-01")
    .join(
        df_mandates.alias("m"),
        on="mandate_id",
        how="inner",  # Use "left" if you want to keep payments with missing mandates
    )
    .withColumn("payment_month", F.date_trunc("month", F.col("p.charge_date")).cast("date"))
    .groupBy("m.merchant_id", "payment_month")
    .agg(
        F.count("p.payment_id").alias("payment_count"),
        F.round(F.sum("p.amount"), 2).alias("payment_volume"),
    )
    .orderBy("m.merchant_id", "payment_month")
)

monthly_merchant_metrics.explain("formatted")
monthly_merchant_metrics.show(10)

print("Here starts 2nd test ---------------------------------------------------------------------------")

# 1.Full join with grouping - filter by non partitioned condition
spark.sparkContext.setJobDescription("Test partitioned payments in join, filter by charge_date")
#DataFrame API
monthly_merchant_metrics = (
    df_payments.alias("p")
    # Optional: filter only successful/settled payments if needed
    .filter(F.col("charge_date") >= "2026-01-01")
    .join(
        df_mandates.alias("m"),
        on="mandate_id",
        how="inner",  # Use "left" if you want to keep payments with missing mandates
    )
    .withColumn("payment_month", F.date_trunc("month", F.col("p.charge_date")).cast("date"))
    .groupBy("m.merchant_id", "payment_month")
    .agg(
        F.count("p.payment_id").alias("payment_count"),
        F.round(F.sum("p.amount"), 2).alias("payment_volume"),
    )
    .orderBy("m.merchant_id", "payment_month")
)

monthly_merchant_metrics.explain("formatted")
monthly_merchant_metrics.show(10)








input("Spark UI at http://localhost:4040 — press Enter to finish...")

spark.stop()
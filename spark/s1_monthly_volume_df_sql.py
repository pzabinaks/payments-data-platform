from common import DATA_DIR, get_spark
from pyspark.sql import functions as F

PAYMENT_FILE_NAME = "payments.parquet"
MANDATE_FILE_NAME = "mandates.parquet"

# 1. Create a local SparkSession
spark = get_spark("task3")

# 2. Read a single Parquet file or an entire partitioned directory
df_payments = spark.read.parquet(f"{DATA_DIR}/{PAYMENT_FILE_NAME}")
df_mandates = spark.read.parquet(f"{DATA_DIR}/{MANDATE_FILE_NAME}")

# 3. Inspect schema and rows
df_payments.printSchema()
df_mandates.printSchema()

# DataFrame API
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


# Spark SQL
# 2. Register both DataFrames as temporary SQL views
df_payments.createOrReplaceTempView("payments")
df_mandates.createOrReplaceTempView("mandates")

monthly_merchant_metrics_sql = spark.sql("""
    SELECT
        m.merchant_id,
        CAST(DATE_TRUNC('month', p.charge_date) AS DATE) AS payment_month,
        COUNT(p.payment_id) AS payment_count,
        ROUND(SUM(p.amount), 2) AS payment_volume
    FROM payments p
    INNER JOIN mandates m
        ON p.mandate_id = m.mandate_id
    WHERE p.charge_date >= TIMESTAMP '2026-01-01 00:00:00'
    GROUP BY
        m.merchant_id,
        CAST(DATE_TRUNC('month', p.charge_date) AS DATE)
    ORDER BY
        m.merchant_id,
        payment_month
""")

monthly_merchant_metrics_sql.explain("formatted")
monthly_merchant_metrics_sql.show(10)


input("Spark UI at http://localhost:4040 — press Enter to finish...")

spark.stop()

import time

from common import DATA_DIR, get_spark
from pyspark.sql import functions as F

PAYMENT_FILE_NAME = "payments.parquet"
MANDATE_FILE_NAME = "mandates.parquet"

# 1. Create a local SparkSession
spark = get_spark("Check_aqe_in_loop")

for round in (1, 2):
    for label, aqe, parts in [
        ("AQE ON, 200", "true", "200"),
        ("AQE OFF, 200", "false", "200"),
        ("AQE OFF, 8", "false", "8"),
    ]:
        spark.conf.set("spark.sql.adaptive.enabled", aqe)
        spark.conf.set("spark.sql.shuffle.partitions", parts)
        spark.sparkContext.setJobDescription(label)
        t0 = time.perf_counter()

        print(f"{round} - {label}: Before read payments: {time.perf_counter() - t0:.2f} s")
        df_payments = spark.read.parquet(f"{DATA_DIR}/{PAYMENT_FILE_NAME}")
        print(f"{round} - {label}: After read payments: {time.perf_counter() - t0:.2f} s")

        print(f"{round} - {label}: DF_PAYMENTS partitions: {time.perf_counter() - t0:.2f} s")

        print(f"{round} - {label}: Before read mandates: {time.perf_counter() - t0:.2f} s")
        df_mandates = spark.read.parquet(f"{DATA_DIR}/{MANDATE_FILE_NAME}")
        print(f"{round} - {label}: After read mandates: {time.perf_counter() - t0:.2f} s")

        # 1.Full join with grouping
        print(f"{round} - {label}: Before 1st use case: {time.perf_counter() - t0:.2f} s")

        use_case_1 = (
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

        print(f"{round} - {label}: After 1st use case: {time.perf_counter() - t0:.2f} s")

        print(f"{round} - {label}: Before 1st use case count(): {time.perf_counter() - t0:.2f} s")
        use_case_1.count()

        print(f"{round} - {label}: After  1st use case count(): {time.perf_counter() - t0:.2f} s")


input("Spark UI at http://localhost:4040 — press Enter to finish...")

spark.stop()

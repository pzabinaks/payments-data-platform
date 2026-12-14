from common import DATA_DIR, get_spark, BRONZE_DIR
from pyspark.sql import functions as F
import time


MANDATE_FILE_NAME = "mandates.parquet"

# 1. Create a local SparkSession
spark = get_spark("Caching")


# FOR JVM warm-up, loading Iceberg classes
spark.sql("""SELECT count(1)
      FROM lake.silver.payments GROUP BY status""").show()

df_mandates = spark.read.parquet(f"{DATA_DIR}/{MANDATE_FILE_NAME}")
df_mandates.createOrReplaceTempView("mandates_view")

# 1 Default

spark.sparkContext.setJobDescription("starting_df")
starting_df = spark.sql("""
                        SELECT m.merchant_id
                              ,CAST(DATE_TRUNC('month', p.charge_date) AS DATE) as payment_month
                              ,p.status as payment_status
                              ,p.payment_id
                              ,p.amount
                          from lake.silver.payments p
                          join mandates_view m
                            on m.mandate_id=p.mandate_id
                       """)


starting_df.write.format("noop").mode("overwrite").save()
starting_df.cache()
t0 = time.perf_counter()
starting_df.count()          # fills the cache
print(f"cache fill (count): {time.perf_counter() - t0:.2f} s")



# 1. Grouped by merchant_id
spark.sparkContext.setJobDescription("by_merchant_df")
by_merchant_df = (
    starting_df
    .groupBy("merchant_id")
    .agg(
        F.count("payment_id").alias("payment_count"),
        F.sum("amount").alias("payment_volume"),
    )
)

t0 = time.perf_counter()


by_merchant_df.write.format("noop").mode("overwrite").save()
print(f"After by_merchant_df: {time.perf_counter() - t0:.2f} s")


# 2. Grouped by payment_month
spark.sparkContext.setJobDescription("by_month_df")
by_month_df = (
    starting_df
    .groupBy("payment_month")
    .agg(
        F.count("payment_id").alias("payment_count"),
        F.sum("amount").alias("payment_volume"),
    )
)

t0 = time.perf_counter()


by_month_df.write.format("noop").mode("overwrite").save()
print(f"After by_month_df: {time.perf_counter() - t0:.2f} s")

# 3. Grouped by payment_status
spark.sparkContext.setJobDescription("by_status_df")
by_status_df = (
    starting_df
    .groupBy("payment_status")
    .agg(
        F.count("payment_id").alias("payment_count"),
        F.sum("amount").alias("payment_volume"),
    )
)

t0 = time.perf_counter()


by_status_df.write.format("noop").mode("overwrite").save()
print(f"After by_status_df: {time.perf_counter() - t0:.2f} s")

starting_df.unpersist()

input("Spark UI at http://localhost:4040 — press Enter to finish...")

spark.stop()
from common import DATA_DIR, get_spark, BRONZE_DIR
from pyspark.sql import functions as F
import time


MANDATE_FILE_NAME = "mandates.parquet"

# 1. Create a local SparkSession
spark = get_spark("small_file_table_test")


# FOR JVM warm-up, loading Iceberg classes
spark.sql("""SELECT payment_status, sum(payment_count) gold_cnt, sum(payment_volume) gold_vol
      FROM lake.gold.merchant_monthly_volume_by_status GROUP BY payment_status""").show()

df_mandates = spark.read.parquet(f"{DATA_DIR}/{MANDATE_FILE_NAME}")
df_mandates.createOrReplaceTempView("mandates_view")

# 1 Default
t0 = time.perf_counter()
spark.sparkContext.setJobDescription("default_df")
default_df = spark.sql("""
                        SELECT m.merchant_id
                              ,CAST(DATE_TRUNC('month', p.charge_date) AS DATE) as payment_month
                              ,p.status as payment_status
                              ,count(1) as payment_count
                              ,sum(amount) as  payment_volume
                          from lake.silver.payments p
                          join mandates_view m
                            on m.mandate_id=p.mandate_id
                          GROUP by merchant_id,payment_status, DATE_TRUNC('month', p.charge_date)
                       """)

print(f"Before default_df: {time.perf_counter() - t0:.2f} s")
default_df.write.format("noop").mode("overwrite").save()
print(f"After default_df: {time.perf_counter() - t0:.2f} s")

spark.conf.set("spark.sql.autoBroadcastJoinThreshold", "-1")

spark.sparkContext.setJobDescription("sort_merge_df")
sort_merge_df = spark.sql("""
                        SELECT m.merchant_id
                              ,CAST(DATE_TRUNC('month', p.charge_date) AS DATE) as payment_month
                              ,p.status as payment_status
                              ,count(1) as payment_count
                              ,sum(amount) as  payment_volume
                          from lake.silver.payments p
                          join mandates_view m
                            on m.mandate_id=p.mandate_id
                          GROUP by merchant_id,payment_status, DATE_TRUNC('month', p.charge_date)
                       """)

print(f"Before sort_merge_df: {time.perf_counter() - t0:.2f} s")
sort_merge_df.write.format("noop").mode("overwrite").save()
print(f"After sort_merge_df: {time.perf_counter() - t0:.2f} s")

spark.sparkContext.setJobDescription("broadcast_hint_df")
broadcast_hint_df = spark.sql("""
                        SELECT /*+ BROADCAST(m) */ 
                               m.merchant_id
                              ,CAST(DATE_TRUNC('month', p.charge_date) AS DATE) as payment_month
                              ,p.status as payment_status
                              ,count(1) as payment_count
                              ,sum(amount) as  payment_volume
                          from lake.silver.payments p
                          join mandates_view m
                            on m.mandate_id=p.mandate_id
                          GROUP by merchant_id,payment_status, DATE_TRUNC('month', p.charge_date)
                       """)

print(f"Before read broadcast_hint_df: {time.perf_counter() - t0:.2f} s")
broadcast_hint_df.write.format("noop").mode("overwrite").save()
print(f"After read broadcast_hint_df: {time.perf_counter() - t0:.2f} s")


input("Spark UI at http://localhost:4040 — press Enter to finish...")

spark.stop()
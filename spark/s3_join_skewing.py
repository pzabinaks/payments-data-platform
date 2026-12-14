from common import DATA_DIR, get_spark, BRONZE_DIR
from pyspark.sql import functions as F
import time


MANDATE_FILE_NAME = "mandates.parquet"

# 1. Create a local SparkSession
spark = get_spark("Skewing")


df_mandates = spark.read.parquet(f"{DATA_DIR}/{MANDATE_FILE_NAME}")

# 1. payments enriched with merchant_id (broadcast is fine here, this is just preparation)
pm = (spark.table("lake.silver.payments")
      .join(F.broadcast(df_mandates.select("mandate_id", "merchant_id")), "mandate_id"))

# 2. create the hot key: ~40% of payments → MER_HOT
pm = pm.withColumn("merchant_id",
        F.when(F.rand(42) < 0.4, F.lit("MER_HOT")).otherwise(F.col("merchant_id")))

pm = pm.localCheckpoint()        # compute once, keep in memory, fixed hot-key assignment
# 3. a merchant-level table to join to (e.g. merchants.parquet, or distinct merchant_ids)
merchants = pm.select("merchant_id").distinct().withColumn("segment", F.lit("x"))

merchants = merchants.localCheckpoint()


pm.count()

spark.conf.set("spark.sql.autoBroadcastJoinThreshold", "-1")
spark.conf.set("spark.sql.adaptive.enabled", "false")
t0 = time.perf_counter()
# 4. the skewed join: ON merchant_id, broadcast OFF → SortMergeJoin
print(f"Broadcast off before: {time.perf_counter() - t0:.2f} s")

skewed = pm.join(merchants, "merchant_id")
spark.sparkContext.setJobDescription("Broadcast off")
skewed.write.format("noop").mode("overwrite").save()
print(f"Broadcast off after: {time.perf_counter() - t0:.2f} s")


# 2 AQE on
spark.conf.set("spark.sql.adaptive.enabled", "true")
spark.conf.set("spark.sql.adaptive.skewJoin.enabled", "true")
spark.conf.set("spark.sql.adaptive.skewJoin.skewedPartitionThresholdInBytes", "1MB")
spark.conf.set("spark.sql.adaptive.advisoryPartitionSizeInBytes", "1MB")

t0 = time.perf_counter()
spark.sparkContext.setJobDescription("Broadcasting of")

print(f"AQE on before: {time.perf_counter() - t0:.2f} s")
skewed = pm.join(merchants, "merchant_id")
spark.sparkContext.setJobDescription("Aqe on")

print("AQE:", spark.conf.get("spark.sql.adaptive.enabled"),
      "skew:", spark.conf.get("spark.sql.adaptive.skewJoin.enabled"))
skewed.write.format("noop").mode("overwrite").save()
print(f"AQE on after: {time.perf_counter() - t0:.2f} s")



input("Spark UI at http://localhost:4040 — press Enter to finish...")

spark.stop()
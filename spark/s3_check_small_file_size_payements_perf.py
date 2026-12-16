import time

from common import get_spark

table_name = "lake.silver.payments_small"

# 1. Create a local SparkSession
spark = get_spark("small_file_table_test")


# 2. check if table exists and if not we create small file size table
if spark.catalog.tableExists(table_name):
    print(f"{table_name} exists")
else:
    print("-- Create payments_small -------------------------------------")
    spark.table("lake.silver.payments").repartition(400).writeTo(
        "lake.silver.payments_small"
    ).create()


# now do the compaction
print("-- Before compacting -------------------------------------")
spark.sql(
    """SELECT count(*) as cnt, 
              sum(file_size_in_bytes) as file_size_in_bytes 
         FROM lake.silver.payments_small.files"""
).show()

spark.sql("""CALL lake.system.rewrite_data_files(table => 'lake.silver.payments_small')""").show()

print("-- After compacting -------------------------------------")
spark.sql("""CALL lake.system.rewrite_data_files(table => 'lake.silver.payments_small')""").show()


# FOR JVM warm-up, loading Iceberg classes
spark.sql("""SELECT payment_status, sum(payment_count) gold_cnt, sum(payment_volume) gold_vol
      FROM lake.gold.merchant_monthly_volume_by_status GROUP BY payment_status""").show()


t0 = time.perf_counter()


print(f"Before read payments_small: {time.perf_counter() - t0:.2f} s")
spark.sql(
    """SELECT status, 
              count(*) silver_cnt, 
              sum(amount) silver_vol 
        FROM lake.silver.payments_small GROUP BY status"""
).show()
print(f"After read payments_small: {time.perf_counter() - t0:.2f} s")


print(f"Before read payments: {time.perf_counter() - t0:.2f} s")
spark.sql(
    """SELECT status, 
              count(*) silver_cnt, 
              sum(amount) silver_vol 
         FROM lake.silver.payments GROUP BY status"""
).show()
print(f"After read payments: {time.perf_counter() - t0:.2f} s")


input("Spark UI at http://localhost:4040 — press Enter to finish...")

spark.stop()

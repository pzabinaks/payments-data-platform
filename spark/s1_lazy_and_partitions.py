from common import DATA_DIR, get_spark
from pyspark.sql import functions as F
import time

PAYMENT_FILE_NAME = "payments.parquet"
MANDATE_FILE_NAME = "mandates.parquet"

# 1. Create a local SparkSession
spark = get_spark("task4")

#spark.conf.set("spark.sql.files.openCostInBytes", str(1024*1024))
spark.conf.set("spark.sql.adaptive.enabled", "false")
spark.conf.set("spark.sql.shuffle.partitions", "8")

print("Default parallelism (CPU cores):", spark.sparkContext.defaultParallelism)
print("maxPartitionBytes:", spark.conf.get("spark.sql.files.maxPartitionBytes"))
print("openCostInBytes:", spark.conf.get("spark.sql.files.openCostInBytes"))

print("Shuffle.partitions:", spark.conf.get("spark.sql.shuffle.partitions"))
print("Sql.adaptive.enabled:", spark.conf.get("spark.sql.adaptive.enabled"))

print(f"Before read payments: {time.perf_counter()}")
df_payments = spark.read.parquet(f"{DATA_DIR}/{PAYMENT_FILE_NAME}")
print(f"After read payments: {time.perf_counter()}")

print(f"DF_PAYMENTS partitions: {df_payments.rdd.getNumPartitions()}")

print(f"Before read mandates: {time.perf_counter()}")
df_mandates = spark.read.parquet(f"{DATA_DIR}/{MANDATE_FILE_NAME}")
print(f"After read mandates: {time.perf_counter()}")

# 3. Inspect schema and rows
df_payments.printSchema()
df_mandates.printSchema()

print(f"Before count payments: {time.perf_counter()}")
df_payments.count()
print(f"After count payments: {time.perf_counter()}")

print(f"Before count mandates: {time.perf_counter()}")
df_mandates.count()
print(f"After count mandates: {time.perf_counter()}")

# 1.Full join with grouping 
spark.sparkContext.setJobDescription("Task use case 1")
print(f"Before 1st use case {time.perf_counter()}")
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
print(f"After 1st use case {time.perf_counter()}")

print(f"Before 1st use case count() {time.perf_counter()}")
use_case_1.count()
print(f"After 1st use case count() {time.perf_counter()}")


# 2. Single table query with where condition 
spark.sparkContext.setJobDescription("Task use case 2")
print(f"Before 2nd use case {time.perf_counter()}")
use_case_2 = (
    df_payments.alias("p")
    # Optional: filter only successful/settled payments if needed
    .filter(F.col("charge_date") >= "2026-01-01")
    .withColumn("payment_month", F.date_trunc("month", F.col("p.charge_date")).cast("date"))
    )
print(f"After 2nd use case {time.perf_counter()}")

print(f"Before 2nd use case count() {time.perf_counter()}")
use_case_1.count()
print(f"After 2nd use case count() {time.perf_counter()}")



# 3. Single table query without where clause
spark.sparkContext.setJobDescription("Task use case 3")
print(f"Before 3rd use case {time.perf_counter()}")
use_case_2 = (
    df_payments.alias("p")
    # Optional: filter only successful/settled payments if needed
    #.filter(F.col("charge_date") >= "2026-01-01")
    .withColumn("payment_month", F.date_trunc("month", F.col("p.charge_date")).cast("date"))
    )
print(f"After 3rd use case {time.perf_counter()}")

print(f"Before 3rd use case count() {time.perf_counter()}")
use_case_1.count()
print(f"After 3rd use case count() {time.perf_counter()}")



# 4.Full join with grouping without where clause and ordering
spark.sparkContext.setJobDescription("Task use case 4")
print(f"Before 4th use case {time.perf_counter()}")
use_case_1 = (
    df_payments.alias("p")
    # Optional: filter only successful/settled payments if needed
    #.filter(F.col("charge_date") >= "2026-01-01")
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
    #.orderBy("m.merchant_id", "payment_month")
)
print(f"After 4th use case {time.perf_counter()}")

print(f"Before 4th use case count() {time.perf_counter()}")
use_case_1.count()
print(f"After 4th use case count() {time.perf_counter()}")


# 5.Select from all payments and grouped only by month
spark.sparkContext.setJobDescription("Task use case 5")
print(f"Before 5th use case {time.perf_counter()}")
use_case_1 = (
    df_payments.alias("p")
    # Optional: filter only successful/settled payments if needed
    #.filter(F.col("charge_date") >= "2026-01-01")
    .withColumn("payment_month", F.date_trunc("month", F.col("p.charge_date")).cast("date"))
    .groupBy("payment_month")
    .agg(
        F.count("p.payment_id").alias("payment_count"),
        F.round(F.sum("p.amount"), 2).alias("payment_volume"),
    )
)
print(f"After 5th use case {time.perf_counter()}")

print(f"Before 5th use case count() {time.perf_counter()}")
use_case_1.count()
print(f"After 5th use case count() {time.perf_counter()}")



input("Spark UI at http://localhost:4040 — press Enter to finish...")

spark.stop()
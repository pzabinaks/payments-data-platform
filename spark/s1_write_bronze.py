from common import DATA_DIR, get_spark, BRONZE_DIR
from pyspark.sql import functions as F

FILE_NAME = "payments.parquet"

# 1. Create a local SparkSession
spark = get_spark("write_bronze")

# 2. Read a single Parquet file or an entire partitioned directory
payments_df = spark.read.parquet(f"{DATA_DIR}/{FILE_NAME}")

# 2. Write payments_df partitioned by first day of the month (Hive-style)
(
    payments_df
    .withColumn("charge_month", F.date_trunc("month", F.col("charge_date")).cast("date"))
    .write
    .mode("overwrite")
    .partitionBy("charge_month")
    .parquet(f"{BRONZE_DIR}")
)

# to check
#input("Spark UI at http://localhost:4040 — press Enter to finish...")

# 4. Stop the SparkSession when finished
spark.stop()
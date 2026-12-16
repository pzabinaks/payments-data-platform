from common import DATA_DIR, get_spark

FILE_NAME = "payments.parquet"

# 1. Create a local SparkSession
spark = get_spark("task1")

# 2. Read a single Parquet file or an entire partitioned directory
df = spark.read.parquet(f"{DATA_DIR}/{FILE_NAME}")

# 3. Inspect schema and rows
df.printSchema()
df.count()
df.show(5)


print(f"rows: {df.count():,}")

# to check
input("Spark UI at http://localhost:4040 — press Enter to finish...")

# 4. Stop the SparkSession when finished
spark.stop()

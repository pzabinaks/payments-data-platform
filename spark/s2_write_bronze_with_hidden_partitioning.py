from common import DATA_DIR, get_spark, BRONZE_DIR
from pyspark.sql import functions as F

FILE_NAME = "payments.parquet"

# 1. Create a local SparkSession
spark = get_spark("write_bronze")

# 2. Read a single Parquet file or an entire partitioned directory
payments_df = spark.read.parquet(f"{DATA_DIR}/{FILE_NAME}")

# 3 Create table
spark.sql(
    """CREATE TABLE IF NOT EXISTS lake.bronze.payments (payment_id STRING,
                                          mandate_id STRING,
                                          amount DOUBLE,
                                          currency STRING,
                                          charge_date TIMESTAMP_NTZ,
                                          status STRING, 
                                          failure_reason STRING) 
                                   USING iceberg PARTITIONED BY (months(charge_date))"""
    )

# 4 Add data to created table 
(
    payments_df
    .writeTo("lake.bronze.payments")
    .using("iceberg")
    .partitionedBy(F.months("charge_date"))
    .createOrReplace()
)

# to check
# input("Spark UI at http://localhost:4040 — press Enter to finish...")

# 4. Stop the SparkSession when finished
spark.stop()

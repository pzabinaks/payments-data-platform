from pyspark.sql import SparkSession
from pathlib import Path

DATA_DIR = str(Path(__file__).resolve().parents[1] / "data/raw/domain")
FILE_NAME = "payments.parquet"
LAKE_DIR = str(Path(__file__).resolve().parents[1] / "spark/lake")
BRONZE_DIR = f"{LAKE_DIR}/hive_bronze/payments"

def get_spark(app_name: str) -> SparkSession:
  # 1. Create a local SparkSession
  spark = (
      SparkSession.builder
      .appName(app_name)
      .master("local[*]")  # Use all available CPU cores in WSL
      .config("spark.sql.session.timeZone", "UTC")
      .config("spark.jars.packages", "org.apache.iceberg:iceberg-spark-runtime-4.1_2.13:1.12.0")
      .config("spark.sql.extensions", "org.apache.iceberg.spark.extensions.IcebergSparkSessionExtensions")              # the IcebergSparkSessionExtensions class
      .config("spark.sql.catalog.lake", "org.apache.iceberg.spark.SparkCatalog")            # the SparkCatalog class
      .config("spark.sql.catalog.lake.type", "hadoop")       # hadoop
      .config("spark.sql.catalog.lake.warehouse", f"{LAKE_DIR}/warehouse")    # a string path built from LAKE_DIR      
      .getOrCreate()
  )
  return spark
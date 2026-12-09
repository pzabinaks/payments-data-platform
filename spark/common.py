from pyspark.sql import SparkSession
from pathlib import Path

DATA_DIR = str(Path(__file__).resolve().parents[1] / "data/raw/domain")
FILE_NAME = "payments.parquet"
BRONZE_DIR = "lake/bronze/payments"

def get_spark(app_name: str) -> SparkSession:
  # 1. Create a local SparkSession
  spark = (
      SparkSession.builder
      .appName("ReadParquetExample")
      .master("local[*]")  # Use all available CPU cores in WSL
      .getOrCreate()
  )
  return spark
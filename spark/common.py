from pathlib import Path

import pyspark
from pyspark.sql import SparkSession

DATA_DIR = str(Path(__file__).resolve().parents[1] / "data/raw/domain")
FILE_NAME = "payments.parquet"
LAKE_DIR = str(Path(__file__).resolve().parents[1] / "spark/lake")
BRONZE_DIR = f"{LAKE_DIR}/hive_bronze/payments"


def get_spark(app_name: str, for_kafka: bool = False) -> SparkSession:
    # 1. Create a local SparkSession
    packages = [
        "org.apache.iceberg:iceberg-spark-runtime-4.1_2.13:1.12.0",
    ]

    if for_kafka:
        packages.append(f"org.apache.spark:spark-sql-kafka-0-10_2.13:{pyspark.__version__}")

    spark = (
        SparkSession.builder.appName(app_name)
        .master("local[*]")  # Use all available CPU cores in WSL
        .config("spark.sql.session.timeZone", "UTC")
        .config("spark.jars.packages", ",".join(packages))
        .config(
            "spark.sql.extensions",
            "org.apache.iceberg.spark.extensions.IcebergSparkSessionExtensions",
        )  # the IcebergSparkSessionExtensions class
        .config(
            "spark.sql.catalog.lake", "org.apache.iceberg.spark.SparkCatalog"
        )  # the SparkCatalog class
        .config("spark.sql.catalog.lake.type", "hadoop")  # hadoop
        .config(
            "spark.sql.catalog.lake.warehouse", f"{LAKE_DIR}/warehouse"
        )  # a string path built from LAKE_DIR
        .getOrCreate()
    )
    return spark

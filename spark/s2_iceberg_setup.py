from common import get_spark

spark = get_spark("s2_iceberg_setup")

for ns in ("bronze", "silver", "gold"):
    spark.sql(f"CREATE NAMESPACE IF NOT EXISTS lake.{ns}")

spark.sql("SHOW NAMESPACES IN lake").show()
spark.stop()

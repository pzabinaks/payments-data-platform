from common import get_spark
from pyspark.sql import functions as F


# 1. Create a local SparkSession
spark = get_spark("write_silver")

# drop table
#spark.sql("DROP TABLE IF EXISTS lake.silver.payments")


#spark.sql("""INSERT INTO lake.silver.payments
#             VALUES (NULL, 'MD1', 1.00, 'EUR', DATE'2026-12-01', 'paid_out', NULL)""")


# 1. Did the NULL row get in?
spark.sql("SELECT * FROM lake.silver.payments WHERE payment_id IS NULL").show()

# 2. Did the INSERT create a snapshot?
spark.sql("""SELECT committed_at, snapshot_id, operation, summary['added-records'] AS added
             FROM lake.silver.payments.snapshots ORDER BY committed_at""").show(truncate=False)

# 3. What does the table say now?
spark.table("lake.silver.payments").printSchema()


print(" ----------------------------- snapshots/history/files/partitions ---------------------------------" )
spark.sql("SELECT * FROM lake.silver.payments.snapshots").show()
spark.sql("SELECT * FROM lake.silver.payments.history").show()
spark.sql("SELECT file_path, partition, record_count, file_size_in_bytes,lower_bounds, upper_bounds FROM lake.silver.payments.files").show()
spark.sql("SELECT * FROM lake.silver.payments.partitions").show()
spark.sql("""SELECT
    file_path,
    record_count,
    readable_metrics.charge_date.lower_bound AS min_charge_date,
    readable_metrics.charge_date.upper_bound AS max_charge_date,
    readable_metrics.amount.lower_bound AS min_amount,
    readable_metrics.amount.upper_bound AS max_amount
FROM lake.silver.payments.files
""").show()

# 4. Stop the SparkSession when finished
spark.stop()

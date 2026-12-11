from common import get_spark
from pyspark.sql import functions as F


# 1. Create a local SparkSession
spark = get_spark("write_silver")





spark.sql("""SELECT * from lake.gold.merchant_monthly_volume_by_status limit 10"""  ).show(truncate=False)



#reconcile check:

# drop table
#spark.sql("DROP TABLE IF EXISTS lake.silver.payments")


#spark.sql("""INSERT INTO lake.silver.payments
#             VALUES (NULL, 'MD1', 1.00, 'EUR', DATE'2026-12-01', 'paid_out', NULL)""")



#print("--compare 2 snapshots --------------------------------------------------------")
#
#print("-- current -------   ")
#spark.sql("""SELECT status, count(*) FROM lake.silver.payments VERSION AS OF 8204759289905839863 GROUP BY status""").show()
#
#
#print("-- before merge -------   ")
#spark.sql("""SELECT status, count(*) FROM lake.silver.payments VERSION AS OF 220569399388132262 GROUP BY status""").show()
#
#print("-- using TIMESTAMP ------")
#spark.sql("""SELECT status, count(*) FROM lake.silver.payments TIMESTAMP AS OF '2026-12-11 08:30:00'  GROUP BY status""").show()
#
#
#
#print("--TEST MOOVING BETWEEN SNAPSHOTS ----------------------------------------------")
#print("-- before rollback to snapshot -----------------")
#spark.sql("""SELECT status, count(*) FROM lake.silver.payments GROUP BY status""").show()
#
#spark.sql("""
#    CALL lake.system.rollback_to_snapshot(
#        table => 'lake.silver.payments',
#        snapshot_id => 220569399388132262
#    )
#""").show(truncate=False)
#
#print("-- after rollback to snapshot -----------------")
#spark.sql("""SELECT status, count(*) FROM lake.silver.payments GROUP BY status""").show()
#
#spark.sql("""
#    CALL lake.system.set_current_snapshot(
#        table => 'lake.silver.payments',
#        snapshot_id => 8204759289905839863
#    )
#""").show(truncate=False)
#
#print("-- after set_current_snapshot back to latest  -----------------")
#spark.sql("""SELECT status, count(*) FROM lake.silver.payments GROUP BY status""").show()

# 1. Did the NULL row get in?
#spark.sql("SELECT * FROM lake.silver.payments WHERE payment_id IS NULL").show()

# 2. Did the INSERT create a snapshot?
#spark.sql("""SELECT committed_at, snapshot_id, operation, summary['added-records'] AS added
#             FROM lake.silver.payments.snapshots ORDER BY committed_at""").show(truncate=False)



# 3. What does the table say now?
spark.table("lake.silver.payments").printSchema()


print(" ----------------------------- snapshots/history/files/partitions ---------------------------------" )
spark.sql("SELECT * FROM lake.silver.payments.snapshots").show(truncate=False)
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

from common import get_spark

# 1. Create a local SparkSession
spark = get_spark("day3_perf_checks")

# 2. SELECT count(*), sum(file_size_in_bytes) FROM lake.silver.payments.files

print("-- Before compacting -------------------------------------")
spark.sql(
    """SELECT count(*) as cnt, 
              sum(file_size_in_bytes) as file_size_in_bytes 
         FROM lake.silver.payments.files"""
).show()

spark.sql("""CALL lake.system.rewrite_data_files(table => 'lake.silver.payments')""").show()

print("-- After compacting -------------------------------------")
spark.sql(
    """SELECT count(*) as cnt, 
              sum(file_size_in_bytes) as file_size_in_bytes 
         FROM lake.silver.payments.files"""
).show()

spark.sql(
    """CALL lake.system.expire_snapshots(table => 'lake.silver.payments', 
                                         older_than => TIMESTAMP '2026-12-14 07:18:00', 
                                         retain_last => 1)"""
).show()

print("-- After expire_snapshots -------------------------------------")
spark.sql(
    """SELECT count(*) as cnt, 
              sum(file_size_in_bytes) as file_size_in_bytes 
         FROM lake.silver.payments.files"""
).show()

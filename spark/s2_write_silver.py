from common import DATA_DIR, get_spark, BRONZE_DIR
from pyspark.sql import functions as F


# 1. Create a local SparkSession
spark = get_spark("write_silver")

# 2. Read a single Parquet file or an entire partitioned directory
payments_df = spark.sql(""" 
                        WITH ranked as (
                        SELECT  payment_id ,
                                mandate_id ,
                                CAST(amount as DECIMAL(12,2)) amount ,
                                currency ,
                                CAST(charge_date as DATE) as charge_date,
                                status , 
                                failure_reason ,
                                ROW_NUMBER() OVER (PARTITION BY payment_id ORDER BY charge_date DESC) as row_num
                          FROM lake.bronze.payments
                        )  
                          select payment_id ,
                                mandate_id ,
                                amount ,
                                currency ,
                                charge_date,
                                status , 
                                failure_reason 
                           from ranked
                          where row_num = 1
                        """
                       )

# 3 Create table
spark.sql(
    """CREATE TABLE IF NOT EXISTS lake.silver.payments (payment_id STRING NOT NULL,
                                          mandate_id STRING,
                                          amount decimal(12,2),
                                          currency STRING,
                                          charge_date DATE,
                                          status STRING, 
                                          failure_reason STRING) 
                                   USING iceberg PARTITIONED BY (months(charge_date))"""
    )

silver_table  = spark.sql("""
                          select payment_id
                          from lake.silver.payments
                          """
                         )
# insert only one time
if silver_table.count() ==0:
  # 4 Add data to created table 
  (
      payments_df
      .writeTo("lake.silver.payments")
      .using("iceberg")
      .partitionedBy(F.months("charge_date"))
      .createOrReplace()
  )

print("---- lake.bronze.payments ----------------------------------")
spark.sql("DESCRIBE TABLE lake.bronze.payments").show(truncate=False)

print("---- lake.silver.payments ----------------------------------")
spark.sql("DESCRIBE TABLE lake.silver.payments").show(truncate=False)


# to check
# input("Spark UI at http://localhost:4040 — press Enter to finish...")

# 4. Stop the SparkSession when finished
spark.stop()

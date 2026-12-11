from common import DATA_DIR, get_spark
from pyspark.sql import functions as F


# 1. Create a local SparkSession
spark = get_spark("write_gold")
MANDATE_FILE_NAME = "mandates.parquet"

# 2 Create table
spark.sql(
    """CREATE TABLE IF NOT EXISTS lake.gold.merchant_monthly_volume_by_status (    
             merchant_id    STRING NOT NULL,
             payment_status STRING NOT NULL,
             payment_month  DATE   NOT NULL,
             payment_count  BIGINT,
             payment_volume DECIMAL(14,2)
             ) USING iceberg  
    """
    )

# 3 read mandates 
df_mandates = spark.read.parquet(f"{DATA_DIR}/{MANDATE_FILE_NAME}")
df_mandates.createOrReplaceTempView("mandates_view")

# 4 Make dataframe for insert
volumes_df = spark.sql("""
                        SELECT m.merchant_id
                              ,CAST(DATE_TRUNC('month', p.charge_date) AS DATE) as payment_month
                              ,p.status as payment_status
                              ,count(1) as payment_count
                              ,sum(amount) as  payment_volume
                          from lake.silver.payments p
                          join mandates_view m
                            on m.mandate_id=p.mandate_id
                          GROUP by merchant_id,payment_status, DATE_TRUNC('month', p.charge_date)
                       """
                      )


(
      volumes_df
      .writeTo("lake.gold.merchant_monthly_volume_by_status").overwritePartitions()	
  )

# to check
# input("Spark UI at http://localhost:4040 — press Enter to finish...")

spark.sql(""" 
          SELECT s.status, s.silver_cnt, g.gold_cnt, s.silver_vol, g.gold_vol
FROM (SELECT status, count(*) silver_cnt, sum(amount) silver_vol FROM lake.silver.payments GROUP BY status) s
FULL OUTER JOIN
     (SELECT payment_status, sum(payment_count) gold_cnt, sum(payment_volume) gold_vol
      FROM lake.gold.merchant_monthly_volume_by_status GROUP BY payment_status) g
  ON s.status = g.payment_status          
""").show()


# 4. Stop the SparkSession when finished
spark.stop()

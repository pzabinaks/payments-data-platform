from common import get_spark
from pyspark.sql import functions as F


# 1. Create a local SparkSession
spark = get_spark("write_silver")

# drop table
#spark.sql("DROP TABLE IF EXISTS lake.silver.payments")


#spark.sql("""INSERT INTO lake.silver.payments
#             VALUES (NULL, 'MD1', 1.00, 'EUR', DATE'2026-12-01', 'paid_out', NULL)""")

spark.sql(""" drop table lake.gold.merchant_monthly_volume_by_status""")

spark.sql("""SELECT status, charge_date, CAST(DATE_TRUNC('month', charge_date) AS DATE) as m  FROM lake.silver.payments limit 10""").show()



# 4. Stop the SparkSession when finished
spark.stop()

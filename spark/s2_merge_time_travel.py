from common import DATA_DIR, get_spark, BRONZE_DIR
from pyspark.sql import functions as F


# 1. Create a local SparkSession
spark = get_spark("merge_test")

# 2. make subset for merge
updates_df = spark.sql(""" 
                        SELECT payment_id
                              ,'charged_back' as status
                          FROM lake.silver.payments
                        where status='paid_out'
                        ORDER BY payment_id 
                        limit 1000                       
                        """
                       ).localCheckpoint()  

updates_df.createOrReplaceTempView("updates")

print("-- Statuses before merge -------------------------------------" )
spark.sql("""SELECT status, count(*) FROM lake.silver.payments GROUP BY status""").show()


spark.sql(""" 
          MERGE INTO lake.silver.payments t
          USING updates u
             ON t.payment_id = u.payment_id
           WHEN MATCHED THEN UPDATE SET t.status = u.status 
            """)

print("-- Statuses after merge -------------------------------------" )
spark.sql("""SELECT status, count(*) FROM lake.silver.payments GROUP BY status""").show()

# to check
# input("Spark UI at http://localhost:4040 — press Enter to finish...")

# 4. Stop the SparkSession when finished
spark.stop()

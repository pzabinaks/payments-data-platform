from common import get_spark
from pyspark.sql import functions as F
from pyspark.sql.types import DoubleType, StringType, StructField, StructType,DecimalType,TimestampType

BOOTSTRAP_SERVERS = "localhost:9092"
TOPIC = "payment_events"


spark = get_spark("payments_kafka_consumer", for_kafka=True)

raw_stream = (
        spark.readStream
        .format("kafka")
        .option("kafka.bootstrap.servers", BOOTSTRAP_SERVERS)
        .option("subscribe", TOPIC)
        .option("startingOffsets", "earliest")
        .load()
    )



#parse content add 
event_schema = StructType(
    [
        StructField("event_id", StringType(), True),
        StructField("payment_id", StringType(), True),
        StructField("mandate_id", StringType(), True),
        StructField("merchant_id", StringType(), True),
        StructField("amount", DecimalType(18, 2), True),
        StructField("currency", StringType(), True),
        StructField("status", StringType(), True),
        StructField("event_time", TimestampType(), True),
    ]
)

bronze_df = (
    raw_stream
    .withColumn("raw_value", F.col("value").cast("string"))
    .withColumn("data", F.from_json(F.col("raw_value"), event_schema))
    .select(
        F.col("data.event_id").alias("event_id"),
        F.col("data.payment_id").alias("payment_id"),
        F.col("data.mandate_id").alias("mandate_id"),
        F.col("data.merchant_id").alias("merchant_id"),
        F.col("data.amount").cast("decimal(18, 2)").alias("amount"),
        F.col("data.currency").alias("currency"),
        F.col("data.status").alias("status"),
        F.col("data.event_time").alias("event_time"),
        F.col("partition").alias("kafka_partition"),
        F.col("offset").alias("kafka_offset"),
        F.col("timestamp").alias("kafka_timestamp"),
        F.col("raw_value"),
    )
)


query = (
    bronze_df.writeStream
    .format("console")                     # sink = your terminal
    .option("truncate", False)             # show full values
    .trigger(processingTime="10 seconds")  # one micro-batch every 10 s
    .start()                               # starts the stream in the background
)
query.awaitTermination()                   # keeps the script alive until Ctrl+C

#spark.sql(
#    """CREATE TABLE IF NOT EXISTS lake.bronze.payment_events (event_id	STRING,
#            payment_id	STRING,
#            mandate_id	STRING,
#            merchant_id	STRING,
#            amount_id decimal(18,2),
#            currency	STRING,	
#            status	STRING,	
#            event_time	TIMESTAMP,
#            kafka_partition	INT,
#            kafka_offset	BIGINT,
#            kafka_timestamp	TIMESTAMP,
#            raw_value STRING) 
#        USING iceberg PARTITIONED BY (days(event_time))"""
#    )
from common import get_spark,LAKE_DIR
from pyspark.sql import functions as F
from pyspark.sql.types import DoubleType, StringType, StructField, StructType,DecimalType,TimestampType
import time

BOOTSTRAP_SERVERS = "localhost:9092"
TOPIC = "payment_events"

#SINK = "iceberg"  # "console" for debugging, "iceberg" for real
CHECKPOINT_DIR = f"{LAKE_DIR}/checkpoints/bronze_windowed"


spark = get_spark("payments_kafka_consumer", for_kafka=True)

raw_stream = (
        spark.readStream
        .format("kafka")
        .option("kafka.bootstrap.servers", BOOTSTRAP_SERVERS)
        .option("subscribe", TOPIC)
        .option("startingOffsets", "latest")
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


windowed_counts = (
    bronze_df
    .withWatermark("event_time", "2 minutes")
    .groupBy(
        F.window("event_time", "1 minute"),
        F.col("status"),
    )
    .agg(
        F.count("*").alias("event_count")
    )
    .select(
        F.col("window.start").alias("window_start"),
        F.col("window.end").alias("window_end"),
        F.col("status"),
        F.col("event_count")
    )
)

writer = (
    windowed_counts.writeStream
    .outputMode("update")
    .trigger(processingTime="10 seconds")
)

query = (
        writer
        .format("console")
        .option("truncate", False)
        .start()
    )

while query.isActive:
    p = query.lastProgress
    if p:
        print(p["batchId"], p.get("eventTime", {}).get("watermark"),
              p["stateOperators"][0]["numRowsDroppedByWatermark"] if p["stateOperators"] else None)
    time.sleep(10)

spark.stop()
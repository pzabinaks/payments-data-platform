from common import get_spark,LAKE_DIR
from pyspark.sql import functions as F
from pyspark.sql.types import DoubleType, StringType, StructField, StructType,DecimalType,TimestampType

BOOTSTRAP_SERVERS = "localhost:9092"
TOPIC = "payment_events"

BRONZE_TABLE = "lake.bronze.payment_events"
SILVER_TABLE = "lake.silver.payment_events"
SINK = "iceberg"  # "console" for debugging, "iceberg" for real
CHECKPOINT_DIR = f"{LAKE_DIR}/checkpoints/silver_payments_events"



spark = get_spark("payments_kafka_consumer")
spark.conf.set("spark.sql.shuffle.partitions", "4")

# 0 create table if not exists
spark.sql(
    """CREATE TABLE IF NOT EXISTS lake.silver.payment_events (event_id	STRING NOT NULL,
            payment_id	STRING NOT NULL,
            mandate_id	STRING,
            merchant_id	STRING,
            amount      decimal(18,2),
            currency	STRING,	
            status	STRING,	
            event_time	TIMESTAMP,
            kafka_partition	INT,
            kafka_offset	BIGINT,
            kafka_timestamp	TIMESTAMP) 
        USING iceberg PARTITIONED BY (days(event_time))"""
    )

    # 1. Read incrementally from the Iceberg Bronze table
bronze_stream = (
        spark.readStream
        .format("iceberg")
        .load(BRONZE_TABLE)
    )



# 2. Deduplicate by event_id within a 10-minute watermark window
silver_df = (
        bronze_stream
        .withWatermark("event_time", "10 minutes")
        .dropDuplicates(["event_id"])
        .filter(F.col("event_id").isNotNull() & F.col("payment_id").isNotNull())
        .select(
             F.coalesce(F.col("event_id"), F.lit("")).alias("event_id"),
             F.coalesce(F.col("payment_id"), F.lit("")).alias("payment_id"),
            "mandate_id",
            "merchant_id",
            "amount",
            "currency",
            "status",
            "event_time",
            "kafka_partition",
            "kafka_offset",
            "kafka_timestamp"
        )
    )



writer = (
        silver_df.writeStream
        .outputMode("append")
        .trigger(availableNow=True)
    )

    # 3. Append deduplicated events into Iceberg Silver


if SINK == "iceberg":
    query = (
            writer
            .format("iceberg")
            .option("checkpointLocation", CHECKPOINT_DIR)
            .toTable(SILVER_TABLE)
        )

elif SINK == "console":
        query = (
            writer
            .format("console")
            .option("truncate", False)
            .start()
        )
else:
    raise ValueError(f"Unsupported SINK: {SINK!r}. Expected 'iceberg' or 'console'.")


query.awaitTermination()                   # keeps the script alive until Ctrl+C

spark.stop()
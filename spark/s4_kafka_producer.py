import json
import random
import time
import uuid
from datetime import datetime, timedelta, timezone

import pyarrow.parquet as pq
from common import DATA_DIR
from confluent_kafka import Producer

BOOTSTRAP_SERVERS = "localhost:9092"
TOPIC = "payment_events"
FILE_NAME = "mandates.parquet"

ts_compact = datetime.now(timezone.utc).strftime("%Y%m%d_%H%M%S")

mandates = pq.read_table(
    f"{DATA_DIR}/{FILE_NAME}",
    columns=["mandate_id", "merchant_id", "currency"],
).to_pylist()


def delivery_report(err, msg) -> None:
    if err is not None:
        print(f"[ERROR] Delivery failed: {err}")
    else:
        key_str = msg.key().decode("utf-8") if msg.key() else "None"
        print(
            f"[SENT] key={key_str} | partition={msg.partition()} | offset={msg.offset()} "
            f"| value={msg.value().decode('utf-8')}"
        )


def build_payment_lifecycle(seq_num: int, mandate: dict, curtime: str) -> list[dict]:
    """Builds the ordered sequence of lifecycle templates without timestamps."""
    payment_id = f"STR_{curtime}_{seq_num:06d}"
    merchant_id = mandate["merchant_id"]
    mandate_id = mandate["mandate_id"]
    currency = mandate.get("currency") or "EUR"
    amount = round(random.uniform(10.0, 250.0), 2)

    # 90% end in paid_out, ~10% end in failed
    terminal_status = "failed" if random.random() < 0.10 else "paid_out"
    statuses = ["submitted", "confirmed", terminal_status]

    return [
        {
            "event_id": str(uuid.uuid4()),
            "payment_id": payment_id,
            "mandate_id": mandate_id,
            "merchant_id": merchant_id,
            "amount": amount,
            "currency": currency,
            "status": status,
        }
        for status in statuses
    ]


def run_producer(
    total_payments: int = 500,
    max_in_flight: int = 25,
    delay_seconds: float = 0.2,
) -> None:
    producer = Producer(
        {
            "bootstrap.servers": BOOTSTRAP_SERVERS,
            "acks": "all",
            "enable.idempotence": True,
        }
    )

    next_seq = 1
    in_flight: list[list[dict]] = []  # Remaining event templates per active payment
    sent_history: list[dict] = []  # Already-stamped events for ~2% duplicate injection

    try:
        while next_seq <= total_payments or in_flight:
            # Keep up to `max_in_flight` payments active at the same time so events interleave
            while len(in_flight) < max_in_flight and next_seq <= total_payments:
                mandate = random.choice(mandates)
                in_flight.append(build_payment_lifecycle(next_seq, mandate, ts_compact))
                next_seq += 1

            # Pick a random active payment and pop its next event template
            active_idx = random.randrange(len(in_flight))
            event = in_flight[active_idx].pop(0)

            # Remove payment from in_flight once its terminal event is popped
            if not in_flight[active_idx]:
                in_flight.pop(active_idx)

            # Stamp event_time at the moment of production
            now = datetime.now(timezone.utc)
            if event["status"] != "submitted" and random.random() < 0.05:
                event_dt = now - timedelta(seconds=random.randint(180, 300))
            else:
                event_dt = now
            event["event_time"] = event_dt.isoformat()

            producer.produce(
                topic=TOPIC,
                key=event["payment_id"].encode("utf-8"),
                value=json.dumps(event).encode("utf-8"),
                on_delivery=delivery_report,
            )
            sent_history.append(event)

            # ~2% duplicates: re-send a previously sent event with
            # the exact same event_id & event_time
            if len(sent_history) > 5 and random.random() < 0.02:
                dup_event = random.choice(sent_history)
                print(
                    f"[INJECT DUPLICATE] event_id={dup_event['event_id']} "
                    f"({dup_event['payment_id']})"
                )
                producer.produce(
                    topic=TOPIC,
                    key=dup_event["payment_id"].encode("utf-8"),
                    value=json.dumps(dup_event).encode("utf-8"),
                    on_delivery=delivery_report,
                )

            producer.poll(0)
            time.sleep(delay_seconds)

        print(f"Finished producing {total_payments} payment lifecycles.")

    except KeyboardInterrupt:
        print("\n[INTERRUPTED] Stopping producer gracefully...")

    finally:
        undelivered = producer.flush()
        print(f"Flush complete. Undelivered messages remaining: {undelivered}")


if __name__ == "__main__":
    run_producer(total_payments=300, max_in_flight=25, delay_seconds=0.15)

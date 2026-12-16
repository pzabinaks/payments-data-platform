import json
from datetime import datetime, timezone
from pathlib import Path

from airflow.sdk import Variable

DEFAULT_ALERT_DIR = Path(__file__).resolve().parents[2] / "airflow_alerts"


def _write_alert(context: dict, event: str) -> None:
    # 1. Read the directory path from your Airflow Variable (or .env AIRFLOW_VAR_MY_VARIABLE_PATH)
    base_dir = Path(Variable.get("NOTIFY_PATH", default=str(DEFAULT_ALERT_DIR)))
    base_dir.mkdir(parents=True, exist_ok=True)
    alert_file = base_dir / "airflow_alerts.jsonl"

    # 2. Extract task instance and execution metadata from context
    ti = context.get("task_instance") or context.get("ti")
    exception = context.get("exception")

    alert_record = {
        "event": event,
        "ds": context.get("ds"),
        "dag": ti.dag_id if ti else None,
        "task": ti.task_id if ti else None,
        "run_id": context.get("run_id"),
        "try": ti.try_number if ti else None,
        "error": str(exception) if exception else "Unknown error",
        "log_url": ti.log_url if ti else None,
        "time": datetime.now(timezone.utc).isoformat(),
    }

    print(alert_record)
    # print(sorted(context.keys()))
    # 3. Append one JSON line (NDJSON format)
    with alert_file.open("a", encoding="utf-8") as f:
        f.write(json.dumps(alert_record) + "\n")


def notify_failure(context: dict) -> None:
    _write_alert(context, "failure")


def notify_retry(context: dict) -> None:
    _write_alert(context, "retry")

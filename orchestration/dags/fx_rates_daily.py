from datetime import datetime, timedelta
from pathlib import Path
import json
from airflow.sdk import dag
from libs.fx_client import make_session, fetch_rates
from libs.alerts import notify_failure,notify_retry
from airflow.providers.google.cloud.hooks.gcs import GCSHook
from airflow.sdk import task
from airflow.sdk.exceptions import AirflowSkipException
import tempfile
from airflow.providers.google.cloud.hooks.bigquery import BigQueryHook
from airflow.sdk import Variable

TRANSFORM_DIR = str(Path(__file__).resolve().parents[2] / "transform")


@dag(
    dag_id="fx_rates_daily",
    start_date=datetime(2026, 11, 1),
    schedule="30 16 * * 1-5",
    catchup=False,
    default_args={
        "retries": 2,
        "retry_delay": timedelta(minutes=1),
        "on_failure_callback": notify_failure,
        "on_retry_callback": notify_retry,
    },
    tags=["fx", "gcs", "bigquery"],
)
def fx_rates_daily():

    @task
    def extract_rates(ds: str) -> str:
        session = make_session()
        rates = fetch_rates(session, ds, ds, "gbp,usd", "ecb")

        filtered_rates = [row for row in rates if row.get("date") == ds]

        if not filtered_rates:
            raise AirflowSkipException(f"No FX rates returned for {ds}. Skipping.")

        file_path = Path(tempfile.gettempdir()) / f"fx_rates_{ds}.json"
        ndjson = "\n".join(json.dumps(row) for row in filtered_rates) + "\n"
        file_path.write_text(ndjson, encoding="utf-8")

        return str(file_path)

    @task
    def load_to_gcs(
        input_file: str,
        ds: str,
    ) -> str:
        """Uploads the local JSON file to GCS, cleans it up, and returns the gs:// URI."""
        config = Variable.get("fx_rates_config", deserialize_json=True)
        bucket_name = config["bucket_name"].removeprefix("gs://")
        loader_sa = config["loader_sa"]

        local_path = Path(input_file)
        object_name = f"fx/dt={ds}/fx_rates.json"

        hook = GCSHook(gcp_conn_id="google_cloud_default", impersonation_chain=loader_sa)
        hook.upload(
            bucket_name=bucket_name,
            object_name=object_name,
            filename=str(local_path),
            mime_type="application/json",
        )

        local_path.unlink(missing_ok=True)
        return f"gs://{bucket_name}/{object_name}"

    @task
    def load_json_to_bq(
        ds: str,  # Expected format: "YYYY-MM-DD" (e.g., "{{ ds }}")
        json_path: str,
    ):

        config = Variable.get("fx_rates_config", deserialize_json=True)
        project_id = config["project_id"]
        dataset_id = config["dataset_id"]
        table_id = config["table_id"]
        loader_sa = config["loader_sa"]

        # 1. Format partition decorator ($YYYYMMDD) for idempotent overwrites
        partition_suffix = ds.replace("-", "")
        partitioned_table_id = f"{table_id}${partition_suffix}"

        # 2. Load from GCS into the specific BigQuery partition
        bq_hook = BigQueryHook(
            gcp_conn_id="google_cloud_default",
            impersonation_chain=loader_sa,
            location="EU",
        )

        configuration = {
            "load": {
                "sourceUris": [f"{json_path}"],
                "destinationTable": {
                    "projectId": project_id,
                    "datasetId": dataset_id,
                    "tableId": partitioned_table_id,
                },
                "sourceFormat": "NEWLINE_DELIMITED_JSON",
                "writeDisposition": "WRITE_TRUNCATE",
                "createDisposition": "CREATE_IF_NEEDED",
                "timePartitioning": {
                    "type": "DAY",
                    "field": "date",
                },
                "schema": {
                    "fields": [
                        {"name": "date", "type": "DATE", "mode": "REQUIRED"},
                        {"name": "base", "type": "STRING", "mode": "REQUIRED"},
                        {"name": "quote", "type": "STRING", "mode": "REQUIRED"},
                        {"name": "rate", "type": "NUMERIC", "mode": "REQUIRED"},
                    ]
                },
            }
        }

        job = bq_hook.insert_job(
            configuration=configuration,
            project_id=project_id,
        )

        return {
            "job_id": job.job_id,
            "row_count": job.output_rows,
            "partition": partition_suffix,
        }

    @task.bash(cwd=TRANSFORM_DIR, max_active_tis_per_dag=1, retries=1,trigger_rule="none_failed")
    def run_dbt(ds: str) -> str:
        return (
            "uv run dbt build --target prod --select source:raw.fx_rates+ "
            f'--vars \'{{"run_date": "{ds}"}}\''
        )

        
    json_file_path = extract_rates()
    file_in_bucket = load_to_gcs(input_file=json_file_path)
    load_json_to_bq(json_path=file_in_bucket) >> run_dbt()


fx_rates_daily()

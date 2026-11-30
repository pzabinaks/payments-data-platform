from datetime import datetime, timedelta
from pathlib import Path
import json
from airflow.sdk import dag
from libs.fx_client import make_session,fetch_rates
from airflow.providers.google.cloud.hooks.gcs import GCSHook
from airflow.sdk import task
from airflow.sdk.exceptions import AirflowSkipException
import tempfile
from airflow.providers.google.cloud.hooks.bigquery import BigQueryHook

GCS_BUCKET = "payments-data-platform-pz01126-raw"
LOADER_SA = "pdp-loader@payments-data-platform-pz01126.iam.gserviceaccount.com"
PROJECT_ID = "payments-data-platform-pz01126"
DATASET = "raw"
BUCKET_NAME = "gs://payments-data-platform-pz01126-raw"
RATES_TABLE = "fx_rates"

@dag(
    dag_id="fx_rates_daily",
    start_date=datetime(2026, 11, 10),
    schedule="30 16 * * 1-5",
    catchup=False,
    default_args={
        "retries": 2,
        "retry_delay": timedelta(minutes=1),   
    },
    tags=["fx", "gcs", "bigquery"],
)
def fx_rates_daily():
    
    @task
    def extract_rates(ds: str) -> str:
        session = make_session()
        rates = fetch_rates(session,ds, ds, "gbp,usd", "ecb")
    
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
        bucket_name: str = GCS_BUCKET,
    ) -> str:
        """Uploads the local JSON file to GCS, cleans it up, and returns the gs:// URI."""
        local_path = Path(input_file)
        object_name = f"fx/dt={ds}/fx_rates.json"

        hook = GCSHook(gcp_conn_id="google_cloud_default",impersonation_chain=LOADER_SA)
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
      project_id: str,
      dataset_id: str,
      table_id: str,
    ):

      # 1. Format partition decorator ($YYYYMMDD) for idempotent overwrites
      partition_suffix = ds.replace("-", "")
      partitioned_table_id = f"{table_id}${partition_suffix}"

      # 2. Load from GCS into the specific BigQuery partition
      bq_hook = BigQueryHook(
        gcp_conn_id="google_cloud_default",
        impersonation_chain=LOADER_SA,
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
                    {"name": "rate", "type": "FLOAT64", "mode": "REQUIRED"},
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

    json_file_path = extract_rates()
    file_in_bucket = load_to_gcs(input_file=json_file_path)
    load_json_to_bq(
      json_path = file_in_bucket,
      project_id = PROJECT_ID,
      dataset_id = DATASET,
      table_id = RATES_TABLE,
    )

fx_rates_daily()
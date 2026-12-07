# Payment handling project documentation



### What it is:

Airflow project with tasks executing on order:
  1. Extract rates - downloads currency rates in json using https://api.frankfurter.dev/v2/rates 
  2. Load rate json to GCP bucket 
  3. Load data from bucket to BigQuery
  4. run_dbt  - Run currency rate transformations: create staging tables and handle fact table of rates

**How to run**
  1. Copy .env.example to .env file. Set variables
  2. uv run --env-file .env airflow standalone
  3. To run test run: uv run --env-file .env airflow dags test dag_id YYYY-MM-DD


  **Running this on Cloud Composer**
|Item |Local environment|What it would be on composer|
|---|---|---|
|orchestration/dags/|Local disk usage|	Environment's GCS bucket (gs://<bucket>/dags/) synced automatically to Airflow workers and schedulers|
|airflow_home/airflow.db|SQLite used with locking issues|Managed Cloud SQL (PostgreSQL) database supporting concurrent writes without locking|
|Log in and roles|ADC login + impersonation|Environment's Service Account (with IAM roles; optional task-level impersonation_chain still supported)|
|Variable handling|.env variables and AIRFLOW_CONN_…|Airflow UI/CLI Variables & Connections, Composer environment variables, or GCP Secret Manager backend|
|Log files| Runnings tests log file not available |Streamed to GCS (gs://<bucket>/logs/) & Cloud Logging, viewable directly in the Airflow UI|
|DAGs deployment|Manual edit / local file save (uv run)|Upload/sync files to gs://<bucket>/dags/ (typically automated via CI/CD like GitHub Actions or Cloud Build)|
|Airflow 3.4.0|Self-installed open-source version (uv / pip local package)|Managed Composer image (Composer 3 currently offers Airflow 2.10/2.11 and Airflow 3.1.x, not 3.4.0 yet)|
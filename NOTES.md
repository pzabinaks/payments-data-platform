TODO: fix clean_dates - dayfirst=True swapped day/month in ISO dates (15,208 rows). Parse both formats explicitly + add date range check.

Docstring on fetch_rates, splitting the long line 39, uv add urllib3, and better commit messages. Ruff and pytest will turn these into a checklist on Day 5.

IMportant that float from pandas can not be same as decimal in db

--SQL reload

for f in sql/03_*.sql sql/04_*.sql sql/05_*.sql sql/06_*.sql sql/08_*.sql; do
    echo "running $f"
    docker exec -i pg psql -U postgres -d payments -v ON_ERROR_STOP=1 < "$f" || break
done




ORA vs GCP:

Database & Analytics Architecture
Oracle Concept                    | GCP Equivalent                            | Key Distinction / Notes
Oracle DB (On-Prem / Exadata)     | AlloyDB for PostgreSQL or Cloud SQL       | AlloyDB is Google's high-performance, enterprise-grade PostgreSQL engine designed to handle heavy transactional/analytical workloads.
Oracle Autonomous Database        | Spanner                                   | Spanner provides horizontal scalability, global consistency, and up to 99.999% availability without sharding.
Oracle Database Sharding          | Cloud Spanner                             | Built natively into the storage architecture; no manual shard management needed.
Oracle PL/SQL                     | Stored Procedures (PostgreSQL / BigQuery) | Rewritten using standard PL/pgSQL (for AlloyDB/Cloud SQL) or BigQuery SQL.
Oracle Data Warehouse (ADW)       | BigQuery                                  | BigQuery is completely serverless and separates compute from storage natively, eliminating database tuning or indexing.

-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
BigQuery
-------------------------------------------------------------------------------------------------------------------------------------------------------------------------------
Data type for amount FLOAT after loading to bigquery!

External tables (still a files in Cloud storage) only for rare selection as much slower.
Native tables for regular access (keeps statisticts), much faster.

Need to remember that LIMIT X does not save reading all the table!

In Bq NEVER select * and give particular column names used only!

Checked impersionationg  pdp-loader that load_bigquery.sh execution does the same for another service accounts!



BQ partitioning and clustering:


Partitions and Clusters can be compared to drawers and folders inside them.

If you check particular drawer (partitioned column condition) rest is untouched. Then inside the drawer you quickly check needed folder (condition on clustered column) as folders are ordered.


Reasonable size of partition is important! 

Using partitioned column in query is critical!

When a table is clustered in BigQuery, the table data is automatically organized based on the contents of one or more columns in the table's schema. 
When data is written to a clustered table, BigQuery sorts the data using the values in the clustering columns.

In BigQuery you avoid full scans mainly by selecting only the columns you need, partitioning by date, and clustering by the columns you filter on most; for point lookups on huge tables there are search indexes.


Important to set require_partition_filter = TRUE to avoid unnecessary high resource demanding queries on partitioned tables.


How to check used GBs:

SELECT
  ROUND(SUM(total_bytes_billed) / POW(1024, 3), 2) AS gib_billed_this_month
FROM `region-eu`.INFORMATION_SCHEMA.JOBS
WHERE creation_time >= TIMESTAMP_TRUNC(CURRENT_TIMESTAMP(), MONTH)
  AND job_type = 'QUERY';



Observations when working on reconile procedure:
-----------------------------------------------
1. Compare to PL/SQL BQ functions cannot do DMLs, can be only 'read only'. So procedure as with out parameter have to be used instead;
2. There are differences in compiler, much less details are checked in BQ and more errors can be raised on real execution (still much better than with Postgree procedures).
3. PL/SQL catches specific named exceptions (WHEN NO_DATA_FOUND THEN, WHEN TOO_MANY_ROWS THEN). BQ uses a single catch-all block (EXCEPTION WHEN ERROR THEN) exposing error details through system variables like @@error.message and @@error.statement_text
4. In PL/SQL you can group related procedures, functions, types, and private variables together into Packages. In BQ there is no concept of packages.
5. In PLSQL variables are declared in a dedicated DECLARE section before the BEGIN keyword. In BQ all DECLARE statements has to follow exaclty after BEGIN before any executable statements.


DBT:
-----------------------------------------------------

Snapshots:

Snaphots are powerful and fast set up way to track changes. dbt adds its own dbt_updated_at, dbt_valid_from and dbt_valid_to. Valid record is having dbt_valid_to as NULL.


There are 2 srategy options: timestamp or check. Timestamp option compares a designated timestamp column (updated_at) against the previous snapshot run.
Check option used when there is no 'updated_at' timestamp colum in table.


In check option Only changes configured check_cols are in scope for tracking. Best practice is to use check_cols: All option - this way we track all the changes.


Snapshot is the only model that cannot be rebuild must be treated very carefully not to lost historical data modifications !!!

Snapshots capture state at run time, so intermediate changes are lost and valid_from is the run time. If full history matters, I’d use CDC or a source audit table instead.


Documentation:
-------------------------------------------------------------
To check undocumented parts package dbt_project_evaluator can be used:
  1. Run: uv run dbt build --select +fct_undocumented_models +fct_documentation_coverage
  2. Query the data in BQ: 
      
     -- Models having no documentation
     SELECT *
       FROM `payments-data-platform-pz01126.dbt_dev.fct_undocumented_models`;

     -- coverage of documentation for models
     SELECT *
       FROM `payments-data-platform-pz01126.dbt_dev.fct_documentation_coverage`; 




-------------------------------------------------------------------------------------------------------
Airflow: 
--------------------------------------------------------------------------------------------------------
To install, navigate to orchestration and execute:
navigate to /orchestration

HOST="raw.githubusercontent.com"
FILE="apache/airflow/constraints-3.4.0/constraints-3.12.txt"
uv pip install --python .venv/bin/python "apache-airflow==3.4.0" --constraint "https://${HOST}/${FILE}"




To install apache-airflow-providers-google:

need to modify project.toml  => requires-python = ">=3.12,<3.13" to  resolve dependencies for every future Python version (including 3.15+), where google-cloud-aiplatform fails against the 3.12 constraints file.

THEN
navigate to /orchestration

uv add "apache-airflow==3.4.0" "apache-airflow-providers-google" --constraints https://raw.githubusercontent.com/apache/airflow/constraints-3.4.0/constraints-3.12.txt




* When you trigger a DAG manually, logical_date defaults to the exact current timestamp in UTC at the moment you trigger the run.
* If I set  schedule="@daily", start_date 30 days ago and catchup=True, then unpause the DAG, in such case 30 runs will be scheduled and started, with each run's logical_date set to midnight.
* Using start_date=datetime.now() is a bug because Airflow re-evaluates your DAG file every few seconds, making start_date a constantly moving target in the future that the scheduler can never reach.

.env file example

AIRFLOW_HOME=/home/../orchestration/airflow_home
AIRFLOW__CORE__DAGS_FOLDER=/home/../orchestration/dags
AIRFLOW__CORE__LOAD_EXAMPLES=False


HOW TO RUN: 

* To start listener process: 

cd ~/dev/payments-data-platform/orchestration
uv run python -c "import sys; print(sys.prefix)"   # expect .../orchestration/.venv
uv run --env-file .env airflow standalone


* To run dag without checking in UI: (dag_id is defined in .py in folder/dags)
   cd ~/dev/payments-data-platform/orchestration
   uv run --env-file .env airflow dags test dag_id


* To stop it press Ctrl+C in CMD or:
ps aux | grep -i airflow | grep -v grep   # see what's still running
pkill -f "airflow"                         # stop all of them


"Retry" approach analyze:
---------------------------------------------------------------------------------------------------------
**upload_files_to_gcs.sh**
- `gcloud storage cp` overwrites objects with the same name, so a retry is OK for fixed file names.
- Risk: the source changes between attempts. `cp` never deletes, so stale files stay in GCS.
  `gcloud storage rsync --delete-unmatched-destination-objects` mirrors the source exactly.
- Better design: a **date parameter** (Airflow passes `{{ ds }}`). Upload only that day's files to
  `gs://…-raw/<table>/dt=YYYY-MM-DD/`. A retry or Clear touches only its own day.
- No date passed means **fail** (no silent default to yesterday: timezone / late-run / backfill risk).
  Use `${1:?usage…}` and validate with `date -d "$1" +%F`.
- Small leftovers: the file count uses `*.parquet` but `cp` copies everything in `domain/`;
  the `cd` in `SOURCE_DIR=$(…)` runs before the `-d` check.

**load_bigquery.sh**
- Idempotent thanks to **`--replace`** (WRITE_TRUNCATE). Without it, `bq load` appends, so every retry
  duplicates the data.
- Load jobs are **atomic**: a failure leaves the table unchanged.
- For daily data, replace the **partition**, not the table: `table$YYYYMMDD --replace`
  (Oracle: `EXCHANGE PARTITION`).


**Recon procedure (recon_run_log / recon_exceptions)**
- Plain INSERTs, so each retry adds rows. That's not wrong: **keeping every run is the audit trail**.
- Store `business_date`, `run_id` (unique per attempt), `started_at`.
- Option A, an `is_last` flag: INSERT + UPDATE, two steps that can become inconsistent and cost extra DML.
- Option B (preferred for logs): **derive** latest in a view:
  `QUALIFY ROW_NUMBER() OVER (PARTITION BY business_date ORDER BY started_at DESC) = 1`,
  then join the exceptions to the latest run_id.
- Rule: append-only logs, derive "current" at read time. Dimensions queried constantly, store it (`is_current`).
- A dbt snapshot doesn't fit: snapshots track **overwritten** rows (merchants), and the log is append-only.
  The reverse design (overwrite a status table + snapshot) loses attempts between snapshot runs.

**dbt incremental (fct_payment_events)**
- MERGE on `unique_key` makes a second run UPDATE matched rows with the same values.
  **Idempotent**, but unnecessary work (part of the ~1.1 GB per run).
- Day 19 bug: `incremental_predicates` filters the **target** side of the MERGE. Target rows outside it are
  invisible, so the source row is NOT MATCHED and gets INSERTed as a duplicate (23,182 duplicates).
- **An incremental MERGE is idempotent only if the target window (predicates) covers at least the
  source window (lookback).**

**Downloaded rates handling** 

| Logical date | Situation	Result
|---|---
|2026-11-27 | published weekday	✅ file overwritten, same content (idempotent)
|2026-11-28	| weekend, API fallback	⏭ skipped (filter)
|2026-12-01	| not published yet	⏭ skipped

**Why do we upload to GCS first instead of loading straight from the local file into BigQuery?**
* If a BigQuery load job fails due to a schema mismatch or temporary quota error, having the raw JSON saved in GCS lets you inspect the exact payload and retry the BigQuery.

* Keeping daily raw files in a GCS bucket gives a cheap, permanent backup if rebuild of BigQuery table from scratch needed

* bq_hook.insert_job(configuration=...) - BigQuery's servers cannot reach into your private Airflow worker's /tmp directory

**Why pass only the URI through XCom?**
* It's a control table, not a staging area. Pass references (a file path, a GCS URI), never the data itself.



**How many runs did your backfill create, and why not 30?**
airflow backfill create --dag-id fx_rates_daily --from-date 2026-10-30 --to-date 2026-11-28 --dry-run

This schedules 21 runs (all the weekend days taken out), because we have this dags configuration: schedule="30 16 * * 1-5"

**What would catchup=True have done with your start_date the moment you unpaused the DAG? When is that desirable?**
Suppose DAG went down for 3 days during a deployment outage, and each run pulls data filtered by ds (fetch_rates(session, ds, ds, ...)). With catchup=True, as soon as the scheduler recovers or you unpause the DAG, Airflow automatically creates and runs the 3 missed daily runs so your BigQuery partitions have zero missing days. With start_date = Nov 1 and catchup=True, unpausing would immediately create a run for every weekday from Nov 1 until today, about 23

**Which parts of your DAG make it safe to rerun?**
* Deterministic logical date (ds) instead of datetime.now()
* Date-partitioned GCS path. Uploading to a deterministic, date-stamped path overwrites that specific day's file in GCS without creating duplicate files or colliding with other days' runs.
* BigQuery partition decorator ($YYYYMMDD) + WRITE_TRUNCATE. Only single days partition is truncated and reloaded
* Strict date filtering + AirflowSkipException.


**Two backfill runs execute at the same time**
* Probably run_id could be added to for tmp file fx_rates_{ds}_{run_id}.json so load.
* BigQuery handles concurrency safely at the storage level without corrupting data—one job wins and overwrites the other, or the losing job fails with a concurrency/serialization conflict

**Reading configuration from .env file**
Reading configuration inside tasks instead of at the top level of your DAG file prevents Airflow from repeatedly executing that lookup every few seconds while parsing your DAGs. Airflow's DAG File Processor re-reads and executes every .py file in dags/ folder every frequently.

-------------------------------------------------------------------------------------------------------------------------------------
**Adding dbt to DAG**
-------------------------------------------------------------------------------------------------------------------------------------
All run will be:
  Extract rates (skip weekend) --> load_to_gcs --> load_json_to_bq --> dbt_build (uv run dbt build)
  Check after dbt :  select source:raw.fx_rates + exit code ≠ 0 → task fails


To check data in fx_rates.date: skip = run-level guard, freshness = table-level monitor

Questions:
**Dbt runs with your OAuth identity, not pdp-loader. Why does that work?**
It works because dbt executes as a local CLI subprocess (uv run dbt build) that reads application Default Credentials (ADC)

**Why carry forward in the mart and not in raw?**
To prevent silent data loss in downstream joins and make data usage more handy. Payments will come in such dates anyway.


**Your payments data covers 2024-12 to 2026-10, but raw.fx_rates starts on 2026-10-30. What would happen if fct_payments joined to the FX mart to compute amount_eur today? What would you need to do first, and what would it cost with your current SQLite setup?**
Backfill for raw.fx_rates from 2024-12-01 till 2026-10-29 should be done, or we have no data to calculate rates from for payments. Taking in account that SQLite is used for metadata and Backfill here is about ~700 days we could get DATABASE IS LOCKED. For such big Backfills here separate script should be considered, fetching and storing all date interval of rates and then load json to BQ


**Cosmos (Astronomer) turns each dbt model into its own Airflow task. What would you gain compared to one dbt build task, and what would it cost?**
Switching from a single dbt build task to Astronomer Cosmos gives  granular per-model visibility, retries, and parallelism inside Airflow, at the cost of higher scheduler overhead, slower total runtime, and more operational complexity—especially on a local SQLite setup.

**Why I picked prod target for run_dbt**
Scheduled pipelines serve consumers, so they write to prod; dev is for people developing model


-------------------------------------------------------------------------------------------------------------------------------------
**Cloude composer and monitoring**
-------------------------------------------------------------------------------------------------------------------------------------
* on_failure_callback fires once, after the final attempt
* on_retry_callback on each non-final failure


**A run is skipped every day for a week because the API changed. Does on_failure_callback fire? What would catch it?**
No, on_failure_callback will not fire. When a task raises AirflowSkipException, Airflow marks both the task and the overall DAG run as skipped (or success for the DAG run if all leaf tasks are skipped), which is treated as a healthy, expected outcome rather than a failure.


**Why is a failure callback on every task (via default_args) noisier than one on the DAG, and when is each useful?**
For example if DAG fans out into 10 parallel tasks (for example, loading 10 currencies or 10 tables simultaneously) and API or BigQuery quota goes down, default_args fires 10 separate alerts.
Useful if Task 1 of a 4-hour DAG fails at minute 5, default_args alerts you immediately at minute 5 rather than waiting until other parallel branches finish hours later.

**Which of your local workarounds (SQLite locks, "Log file not found", dags test logs only in the terminal) disappear on Composer, and why?**
All three of those local workarounds disappear completely on Google Cloud Composer because Composer provisions a distributed, managed production architecture with dedicated PostgreSQL storage, centralized GCS/Cloud Logging, and separate worker/scheduler pods.



-------------------------------------------------------------------------------------------------------------------------------------
**# **Apache Spark**
-------------------------------------------------------------------------------------------------------------------------------------

## What is Spark
* **Apache Spark** is an open-source, distributed data processing engine designed for fast, large-scale data analytics and ETL workloads across clusters (or locally across multiple CPU cores using `local[*]`).
* It runs on the JVM (Java) and provides a Python API (**PySpark**) allows to process structured data using DataFrames or standard SQL.

## Lazy Evaluation
* **Transformations** (`read`, `filter`, `join`, `withColumn`, `groupBy`) are **lazy**—Spark does not process data immediately; it builds a logical execution plan (DAG).
* **Actions** (`show()`, `count()`, `collect()`, `write`) are **eager**—they trigger actual computation.
* Lazy evaluation allows Spark's **Catalyst Optimizer** to perform **column pruning** (reading only needed columns) and **predicate pushdown** (pushing `WHERE` filters down to the Parquet scan before joins).

## DataFrame API vs. Spark SQL (`createOrReplaceTempView`)
* **DataFrame API:** Chain Python transformations (`.join()`, `.withColumn()`, `.groupBy().agg()`). Use `.alias("p")` to avoid ambiguous column names across joined tables.
* **Spark SQL:** Call `df.createOrReplaceTempView("table_name")` to register a lightweight, zero-copy session-scoped view and query it with `spark.sql("""SELECT ...""")`.
* Both compile down to the exact same physical execution plan.

## Inspecting Execution Plans (`.explain("formatted")`)
* Calling `df.explain("formatted")` prints a readable physical execution plan without running the job.
* Useful for verifying:
  * **`ReadSchema`:** Confirming unused Parquet columns are skipped.
  * **`PushedFilters` / `PartitionFilters`:** Confirming date/partition filters happen during file scanning.
  * **Join strategy:** Checking whether Spark chose a fast `BroadcastHashJoin` or a shuffle-heavy `SortMergeJoin`.

## Partitions & Adaptive Query Execution (AQE)
* **Input partitions (`df.rdd.getNumPartitions()`):** Determined by file size, CPU cores (`defaultParallelism`), `maxPartitionBytes` (128 MB default), and `openCostInBytes` (4 MB floor per split—which is why a 6.7 MB file splits into 2 partitions even on 16 cores).
* **Adaptive Query Execution (`spark.sql.adaptive.enabled`):** Enabled (`"true"`) by default. Dynamically optimizes plans at runtime by merging tiny/empty shuffle partitions (down from the default 200), switching join strategies mid-query, and handling data skew. Setting it to `"false"` forces Spark to stick to its static pre-run plan.

## Hive-Style Partition Layout
* Organizes output folders using `key=value` directory names (e.g., `payments_by_month/payment_month=2026-01-01/part-00000.parquet`).
* **Writing:** Add a partition column and use `.write.mode("overwrite").partitionBy("payment_month").parquet("output/path/")` (optionally `.repartition("payment_month")` first to produce one file per folder).
* **Reading:** Point `spark.read.parquet("output/path/")` at the **parent root folder**. Spark automatically discovers `payment_month` as a column and skips reading irrelevant folders when filtering on it (**partition pruning**).

## AQE option analyze
* 200 shuffle partitions without AQE is the slowest: about 45–85% slower than the alternatives, for the same work. With only ~10k rows after the partial aggregation, most of the time goes into scheduling 200 tiny tasks.

* AQE gets close to the hand-tuned value (0.51 s vs 0.40 s) without you knowing the right number in advance. The small remaining gap is AQE's own overhead: it runs the first stage, inspects the sizes, then re-plans the rest.

* Round 1 is meaningless for comparison: the cold JVM and the first disk read make the first variant look 5× slower. Always warm up before benchmarking. This applies to Oracle too (buffer cache).

* Scale matters: on 1M rows the differences are fractions of a second. On a real cluster with hundreds of GB, the wrong partition count means stages that take minutes instead of seconds, or tasks that run out of memory. That's why AQE is on by default since Spark 3.2, and why "check the shuffle partitions" is a standard Spark tuning question.


## S1_day1 questions to answer
**What's the difference between a narrow and a wide transformation? Give two examples of each from your code:**
* In narrow transformations (No Shuffle) each input partition contributes to at most one output partition. Spark processes each partition independently in memory on the same CPU core without transferring data across workers. Very fast—no network I/O or disk spill required.

* In wide transformations (Triggers a Shuffle) data from a single input partition must be split and sent to multiple output partitions so rows with the same key end up together. Spark has to write intermediate files to disk and transfer them across the network (Shuffle / Exchange). Expensive—involves disk writes, network transfer, and serialization.

* s1_read_bronze.py line: "... filter(charge_date >= '2026-01-01') ..."  is narrow—each partition filter and format its own rows locally.
 
* s1_read_bronze.py line: " ..join.. on="mandate_id" and " .groupBy("m.merchant_id", "payment_month") .."  is or wide transformation - Spark must shuffle rows across partitions so all payments for the same merchant_id  land in the same partition to be summed.

**Why did the transformations take milliseconds, and the count() seconds?:**
* Because before the count() spark only makes the logical execution plan and no real computation is done.

**About filters and partition pruning**
* PushedFilters: Opens a Parquet file, reads its metadata footer, and skips internal row groups/blocks inside the file

* PartitionFilters: Skips entire folders (charge_month=2025-12-01/) without even opening the Parquet files inside

* PushedFilters: [IsNotNull(charge_date), GreaterThanOrEqual(charge_date,2026-01-01 00:00:00.0)] - Spark adds IsNotNull because >= comparisons never match NULL values, allowing it to skip blocks containing only nulls

* Spark's PushedFilters corresponds to BigQuery Clustering and Oracle Zone Maps / Storage Indexes—all three inspect min/max statistics inside storage blocks to skip irrelevant rows when filtering on non-partition columns (like filtering on charge_date inside an unpartitioned Parquet file, or filtering on merchant_id inside a partitioned BigQuery table)



## Spark day 2 

**Constraints**
* constraints belong in explicit DDL; createOrReplace/CTAS takes the schema from the DataFrame and can silently drop them; Iceberg can't add NOT NULL later.

* Because lower_bounds and upper_bounds in .files are stored as raw BINARY bytes, querying .files directly prints hex bytes. To see human-readable min/max bounds per file, query readable_metrics in the .files table instead. 

SELECT
    file_path,
    record_count,
    readable_metrics.charge_date.lower_bound AS min_charge_date,
    readable_metrics.charge_date.upper_bound AS max_charge_date,
    readable_metrics.amount.lower_bound AS min_amount,
    readable_metrics.amount.upper_bound AS max_amount
FROM lake.bronze.payments.files


## Questions from day 2

**How does Iceberg make a commit atomic without a database server?**
*  Iceberg makes commits atomic without a database server by combining immutable metadata files (copy-on-write metadata tree) with a single atomic pointer swap (Compare-And-Swap / CAS) at the catalog or filesystem level

**Hidden partitioning vs partitionBy("charge_month"): what problem does it solve for people querying the table?**
* Hidden partitioning (PARTITIONED BY (months(charge_date))) solves the accidental full-table scan problem caused when analysts query the natural timestamp/date column (charge_date) instead of knowing about—and explicitly filtering on—a separate physical partition column (charge_month).

**MERGE of 1,000 rows rewrote 990,529: why, and when would merge-on-read be better?**
* File that contains even one updated row will be rewritten completely. For small regular updates merge-on-read together with compacting is the way to go.

**Iceberg snapshots vs Oracle flashback/undo: what corresponds to UNDO_RETENTION, and why must expire_snapshots run regularly?**
* In Iceberg, snapshot expiration (expire_snapshots / older_than / retain_last) corresponds directly to Oracle's UNDO_RETENTION, and expire_snapshots must run regularly to reclaim storage space from orphaned Parquet data files and keep metadata scanning fast.


**Map your setup to real Banking stack: what replaces the hadoop catalog, the local warehouse folder, and your laptop running Spark?**
Local - banking usage
* Hadoop Catalog (type = hadoop, version-hint.text on local disk)  - Iceberg REST catalog (e.g., BigLake Metastore on CGP )
* Local WSL Folder(/home/pzabinaks/.../warehouse/)   - Locked-down GCS Bucket (or S3)
* Local Spark (master("local[*]"))  - Serverless Spark / Managed Clusters (e.g., Dataproc Serverless, Dataproc on GKE, or AWS EMR)
* Identity & Secrets(Local gcloud ADC + .env file) - Dedicated Service Accounts + Workload Identity + GCP Secret Manager

**Why can't Iceberg add NOT NULL to an existing column, and what does that mean for how you create tables?**
* Iceberg cannot add a NOT NULL constraint to an existing optional (NULL) column because doing so would break backward compatibility with older snapshots and existing Parquet data files that might already contain NULL values.


## Spark day 3: Performance tuning 

**Query any Iceberg metadata table by appending .table_name to your table identifier (e.g., SELECT * FROM lake.silver.payments.files)**

| Metadata Table | What Information It Shows | Common Use Cases |
| :--- | :--- | :--- |
| **`.snapshots`** | Every commit made to the table (`committed_at`, `snapshot_id`, `parent_id`, `operation`, and `summary` map). | Finding `snapshot_id`s for time travel/rollback, or checking added/deleted record counts per commit. |
| **`.history`** | Commit lineage (`made_current_at`, `snapshot_id`, `parent_id`, `is_current_ancestor`). | Auditing rollbacks (`is_current_ancestor = false` highlights orphaned branches after a rollback). |
| **`.files`** | Every active data/delete file in the current snapshot (`file_path`, `record_count`, `file_size_in_bytes`, `lower_bounds`, `upper_bounds`, `readable_metrics`). | Detecting the **small files problem**, checking file sizes before compaction, and inspecting min/max column bounds. |
| **`.partitions`** | Aggregated stats per partition (`partition`, `record_count`, `file_count`, `total_data_file_size_in_bytes`, `last_updated_at`). | Spotting **data skew** across months/days or finding partitions with too many small files. |
| **`.manifests`** | Manifest files tracking groups of data files (`path`, `length`, `added_snapshot_id`, `added_data_files_count`, `deleted_data_files_count`). | Troubleshooting slow query planning caused by too many small manifest files. |
| **`.entries`** | Individual manifest entries showing file lifecycle status (`status`: `0`=EXISTING, `1`=ADDED, `2`=DELETED, `snapshot_id`, `data_file`). | Tracing which commit added or logically deleted a specific Parquet file. |
| **`.refs`** | Branches and tags pointing to specific snapshots (`name`, `type`, `snapshot_id`, `max_reference_age_in_ms`). | Inspecting Iceberg **branches** (Write-Audit-Publish) and **tags** (e.g., `end_of_year_2026`). |
| **`.metadata_log_entries`** | History of `v*.metadata.json` files (`timestamp`, `file`, `latest_snapshot_id`). | Debugging catalog commits and metadata version history.


**What affects parquet files and how to compact and clean old**
* Copy-on-write MERGE/UPDATE: every data file that contains at least one affected row is rewritten as a new Parquet file with all its rows (changed and unchanged). Files without affected rows stay untouched. The old files remain on disk, because older snapshots still reference them (that's what makes time travel possible).

* Compaction (CALL lake.system.rewrite_data_files(table => 'lake.silver.payments')) merges many small files into fewer, larger ones for faster reads. It creates a new snapshot, and the replaced small files are still kept for the older snapshots.

* Expiring snapshots (CALL lake.system.expire_snapshots(table => 'lake.silver.payments', older_than => TIMESTAMP '…', retain_last => N)) deletes old snapshots and the data files that no remaining snapshot references. This is what actually frees the disk space, and after it, time travel to the expired snapshots is no longer possible.

* Typical maintenance order: compaction → expire_snapshots (and occasionally remove_orphan_files for files left behind by failed writes).

**Tags**
* Tag is a named, immutable pointer to a specific snapshot_id—just like a Git tag—that lets bookmark important historical milestones (like month-end closes, regulatory audits, or ML training datasets) so you can query them by a human-readable name and protect them from being deleted by expire_snapshots.

* Example: ALTER TABLE lake.silver.payments CREATE TAG `month_end_2026_11` RETAIN 365 DAYS;  SELECT … FROM lake.silver.payments VERSION AS OF 'month_end_2026_11';


**Small file sizes**
* The small-files problem really hurts on object storage (S3, GCS): every file open is a network request with tens of milliseconds of latency, and listing and planning grow with the file count. 400 files becomes 400 requests; 400,000 files, which real streaming tables reach within days, becomes a job that spends most of its time opening file

* On local machine tests same payment table (22 files) copied to payments_small (400 files). Storage size for second is +27% and reads from second is slower about 1.8 times. After compaction 400 files moved to 1 -  read was 2.2 faster. On object storage (S3/GCS) the effect is much larger, because every file open is a network request

**Join strategies**

* Broadcast is about 3.5× faster here and avoids two shuffles; the hint overrides the threshold; and the 12 MiB in-memory size of the broadcast table is the risk to watch
* With using hints has to be careful as if table size grows it can come up later as a performance issue

**Skewing**
* Skew = one key holds most of a partition, so one task becomes the straggler and the stage waits for it (with spill and OOM risk). Detect it in Stages → Summary Metrics, where Max ≫ Median. Fix 1: AQE skew join (skewJoin.enabled). It splits the big partition and copies the other side's matching partition. Verify SortMergeJoin(skew=true) in the final plan, because it applies only when a shuffle read sits directly under the Sort on both sides of the SMJ. Fix 2: broadcast the small side, which avoids the shuffle completely. Fix 3: salting, by hand, when both sides are large for the hot key.

**Caching**
* In s3_caching.py with three reuses, caching here only broke even. The first action after cache() is the most expensive query of all, because it does the full scan and join and builds the in-memory cache. Each later query saves ~0.4 s, so you need several reuses before the cache pays off. On a cheap source (a 7.6 MiB local file) the gain is small. It gets big when the source is expensive: a remote warehouse, a JDBC read from Oracle, or a heavy join you would otherwise recompute 10 times in one job.
* cache() vs localCheckpoint() - cache() keeps a DataFrame's full lineage graph(always has to be paired with .unpersist() ). localCheckpoint() cuts off the lineage graph completely


## Questions from day 3
**1. Your "Spark job is slow" checklist: in what order would you look at the UI, and what would you look for at each step?**
1. Jobs Tab (Find which action took the time)
2. SQL / DataFrame Tab (Check the physical plan & data read). Click the slow query and inspect the visual plan boxes: Number of output rows & bytes read / Join strategy(SortMergeJoin vs BroadcastHashJoin) / Exchange (Shuffle) sizes
3. Stages Tab (Find which stage is the bottleneck). Compare Duration, Input, Shuffle Read, and Shuffle Write across all stages in the slow job
4. Stage Details -> Summary Metrics & Tasks Table. For Summary Metrics check: Data Skew (Max >> Median) / Spill (Memory / Disk) / Garbage Collection (GC Time)
5. Executors Tab (Verify hardware & memory health). Check Storage Memory /  Failed Tasks

**Compaction vs expire_snapshots: what does each do, and why do you need both?**
* Compaction (rewrite_data_files) merges many small Parquet files into fewer, larger files to speed up query reads
* Expire_snapshots deletes old snapshot metadata and unreferenced historical files to reclaim storage space
* As compaction creates new compacted files without deleting the old small files expire_snapshots is necessary here to remove replaced files

| | cache() | localCheckpoint() |
| :--- | :--- | :--- |
| When it runs|	lazy (filled by the first action) |	eager (computes immediately) |
| Format	|columnar, compressed (25 MiB) |	plain rows (179 MiB) |
| Lineage	| kept |	cut |
| Executor dies|	lost partitions are recomputed from lineage	| data is gone, job fails |
| Cleanup	| unpersist()	| unpersist() too (it's also in the block manager) |


**Broadcast vs sort-merge join: when is each right, and what's the risk of broadcasting?**
* Broadcast Hash Join (BroadcastHashJoin) - good to use when we join big fact table(payments) to dimension table(merchants) where smaller table fits in memory
* Sort-Merge Join (SortMergeJoin) - good to use when we have to join 2 big tables (for example multi GB sized) or when skew handling via AQE is needed on large keys
* Broadcasting a table that is too large (forced by F.broadcast(df)) can cause severe memory and stability failures: Executor OutOfMemoryError (OOM) / Driver OutOfMemoryError or Timeout

**How do you recognise skew in the UI, and what are your three fixes (AQE, salting, isolating the hot key)?**
* Stages tab and check two places ->  Summary Metrics table (Top of Stage Details): Compare the Median (50th percentile) column against the Max column:
  - Duration
  - Shuffle Read Size / Records
  - Spill (Memory / Disk)

* Fixing
  - Adaptive Query Execution (AQE) Skew Join. When spark.sql.adaptive.enabled and spark.sql.adaptive.skewJoin.enabled are "true", Spark inspects shuffle partition sizes at runtime. If a partition exceeds both skewedPartitionFactor (default 5x median size) and skewedPartitionThresholdInBytes (default 256 MB), AQE automatically splits the skewed partition into smaller sub-partitions and duplicates the matching key rows from the other table so multiple tasks process it in parallel.
  - Salting the Join / GroupBy Key (Works for both Joins and Aggregations). Break up a hot key by appending a random integer ("salt" from 0 to N-1, e.g., 0..9) so Spark spreads that single hot key across N different partitions instead of 1
  - Isolating the Hot Key. Split the query into two separate branches—process the normal keys normally, and handle the hot key(s) separately with a broadcast join or dedicated logic, then unionAll the results


**When is caching worth it, and when is it a mistake?**
* Caching (df.cache() / df.persist()) is worth it when a DataFrame is expensive to compute and reused across multiple actions, and it is a mistake when the DataFrame is used only once, is larger than available executor RAM


--------------------------------------------------------------------------------
## Spark day 4: Kafka + Structured Streaming
--------------------------------------------------------------------------------

* Everything before the first ':' becomes the Kafka message key (in this case payment_id value, like pay_101)
* The position belongs to the group, stored in __consumer_offsets, and it survives consumer restarts.
* LAG = LOG-END-OFFSET − CURRENT-OFFSET: the backlog, and the main health metric.
* --from-beginning / auto.offset.reset=earliest applies only when the group has no committed offset.
* To replay: use a new group, or --reset-offsets --to-earliest --execute (with the group stopped).
* A consumer never "finishes". It reads the backlog, then waits for new messages.
* If there is a need to recreate the topic, checkpoint has to be deleted, too
* Parallelism is capped by the partition count. With 3 partitions you get 3 reading tasks, even on 16 cores (unless you set the minPartitions option, which splits offset ranges). More partitions = more possible parallelism, for Spark and for consumer groups alike.
* Streaming creates small files: 3 files every 10 seconds ≈ 26,000 files per day. That's Day S3's small-files problem in its most common real form. The fix is the same as Day S3: scheduled rewrite_data_files + expire_snapshots, or a longer trigger interval.
* The watermark is computed at the end of a batch and applied in the next one. The very first late events got in because there was no watermark yet. From now on, late events with event_time older than the watermark are dropped.
* Iceberg strictly enforces NOT NULL (required) constraints, DataFrame's event_id and payment_id columns are currently marked nullable (optional) because they came from a nullable Bronze table / JSON parser. To fix this Explicitly assert non-nullability: 


**Topics**

Delete the existing topic
docker exec -it kafka-broker /opt/kafka/bin/kafka-topics.sh \
  --bootstrap-server localhost:9092 \
  --delete \
  --topic payment_events


Create topic with 3 partitions
docker exec -it kafka-broker /opt/kafka/bin/kafka-topics.sh \
  --bootstrap-server localhost:9092 \
  --create \
  --if-not-exists \
  --topic payment_events \
  --partitions 3 \
  --replication-factor 1


describe topic: 
docker exec -it kafka-broker /opt/kafka/bin/kafka-topics.sh \
  --bootstrap-server localhost:9092 \
  --describe \
  --topic payment_events

## Questions:

**What happens to buffered messages if you skip flush() and the script ends?**
* messages still sitting in the producer's internal memory buffer are silently lost and never reach Kafka

**What does acks=all actually guarantee with your RF=1? And what would it guarantee with RF=3 and min.insync.replicas=2?
*  The Kafka broker will not send a success acknowledgment back to the producer until the partition leader and every in-sync replica (ISR) have written the message to their local logs

**Spark doesn't use the consumer group from Task 3. Where Spark keeps its Kafka offsets, and why?**
* Spark stores offsets in its own checkpoint, not in a Kafka consumer group


**What happens if you delete the checkpoint folder and restart?**
* Spark loses all memory of what it has already processed and treats the restart as a brand-new stream from scratch


**Why does Kafka + checkpoint + Iceberg give exactly-once in the table, even though Kafka delivery itself is at-least-once?**
* By pairing deterministic replay on the read side with idempotent, atomic commits on the write side. Even though Kafka can deliver the same message more than once, those three components coordinate every micro-batch using a shared batch_id.


**Why a watermark at all?**
* A watermark lets you trade completeness for bounded memory and low latency: you accept late data up to a realistic deadline (like the 3–5 minute delays in your producer) without letting one extreme straggler hold your pipeline's memory hostage forever.

**Append vs update to Iceberg**
* Use append mode whenever you want simple, low-overhead writes and can wait for the watermark to finalize a time window (like your 1-minute Gold metrics).
* Use update + foreachBatch (MERGE INTO) only when downstream dashboards need to see live, constantly changing numbers before the watermark closes, or when maintaining a latest-state dimension/entity table (silver.payments).



--------------------------------------------------------------------------------
## CI/CD
--------------------------------------------------------------------------------

* Tabs in YAML are a classic CI and Kubernetes problem. I checked it locally with a YAML parser (python -c "import yaml; yaml.safe_load(open(...))"). Linters like yamllint catch it before pushing.

## Questions for day 1

**Why uv sync --locked in CI, not a plain uv sync?**
* uv sync --locked guarantees reproducible builds and catches forgotten lockfile updates.With --locked, CI fails if pyproject.toml and uv.lock disagree, instead of quietly resolving new versions. Without it, CI could test different package versions than your laptop.

**Why run CI on pull_request and on push to main?**
* Running CI on both pull_request and push to main protects your codebase at two different stages: before code enters main, and after main actually changes.A PR is tested against main as it was when the PR ran. If another PR was merged in between, the combination in main has never been tested. The push run tests the real result, and the badge reflects it.

**Your repo has three uv projects (root, orchestration/, spark/). What does this CI test, and what doesn't it?**

*What it tests:*
* Root dependencies
* Code formatting/linting across all folders: uv run ruff check
* Root tests only

*what it does not:*
* spark/ dependencies & tests: Nothing in spark/pyproject.toml / spark/uv.lock is installed or tested.
* orchestration/ dependencies & tests: Nothing in orchestration/pyproject.toml / orchestration/uv.lock is installed or tested.

* ruff only reads the spark and orchestration code, it doesn't run it. So an import error, or a DAG that fails to load, wouldn't be caught. A possible next step: separate jobs per uv project, and an Airflow DagBag import test, the standard "do all DAGs parse?" check.

## dbt in CI, without any keys -Day 2

**New terraform/ci_wif.tf for CI**

APis:

*IAM - Identity and Access Management:Manages service accounts, IAM roles, permissions, and Workload Identity Pools/Providers*
*iamcredentials - IAM Service Account Credentials API: Generates short-lived OAuth2 access tokens and signs blobs so an external identity can temporarily impersonate a GCP service account*
*sts  - Security Token Service API: Exchanges an external OIDC token (like the one issued by GitHub Actions during a workflow run) for a temporary Google Cloud federated access token.*

*disable_on_destroy = false* - Running terraform destroy removes the resource from Terraform's state file without turning off the APIs in Google Cloud, keeping shared project-level APIs safely active.



* The provider name and SA email are identifiers, not credentials. Without a valid GitHub OIDC token from your repo they're useless. You can put them in the workflow file directly, or in GitHub Variables (Settings → Secrets and variables → Actions → Variables tab, not Secrets).

## Questions for day 2

**Why is a JSON key in GitHub Secrets worse than WIF, even though secrets are encrypted?**
* JSON service account key is a long-lived, static credential, whereas Workload Identity Federation (WIF) issues short-lived, cryptographically bound tokens that expire automatically.

**What exactly does attribute_condition protect against?**
* It prevents any GitHub repository other than yours from exchanging a GitHub OIDC token through your Workload Identity Pool

**Why should only the dbt job get id-token: write, and not the whole workflow?**
* Granting it to the job level (jobs.<job_name>.permissions) instead of the top-level workflow follows the principle of least privilege: only the specific job that actually authenticates to Google Cloud gets permission to request an OIDC token



## Data governance and privacy

*PII - personally identifiable information—any data that can identify, contact, or locate a specific person, either on its own or combined with other details*

**BigQuery security works in layers, and each layer has to allow access:**
1. dataset / table IAM   → may you read this table at all?          (dataViewer)
2. column policy tags    → may you see this column raw / masked?    (fineGrainedReader / maskedReader)
3. row access policies   → which rows do you see?                   (optional, not set up here)

**Foundings:**
* Project ownership (roles/owner) or BigQuery dataset/table ownership (roles/bigquery.dataOwner / roles/bigquery.admin) does NOT automatically bypass Data Catalog Policy Tags (fine-grained access control)
* Masking of marts table like dim_customer PII data still leaves staging and raw open for access. Has to be handled properly for GDPR in all places
* Terraform applies are partial and non-transactional. Terraform cannot roll back already-created resources if an error occurs halfway through terraform apply
* Policy Tag and a Data Policy are two separate Google Cloud resources with different resource IDs, different APIs, and different IAM roles.
  1. BigQuery looks at the column and finds its Policy Tag.
  2. BigQuery checks if the querying user has Fine-Grained Reader on that Policy Tag:
	  - Yes: Returns the real, unmasked data.
	  - No: Looks for a Data Policy linked to that Policy Tag and checks if the user has Masked Reader on that Data Policy.
		  - Yes: Applies the masking rule (SHA256 / DEFAULT_MASKING_VALUE) and returns the masked result.
		  - No: Blocks the query with Access Denied


* pdp-ci can attach the PII tags, but it can't read name or email from the result. It has neither fineGrainedReader nor maskedReader. CI doesn't need to see personal data to test that the pipeline works, and now it can't. That's least privilege applied to PII.

## Questions

**Is a SHA-256-hashed email anonymous under GDPR? Why or why not?**
* The same email always gives the same hash. Analysts can still count distinct customers or join on it, which is the point of SHA-256 masking.
But that also means it's pseudonymised, not anonymous. Anyone with a list of email addresses (a leaked list, the company's CRM export) can hash them all and match them against these values. An unsalted hash of a guessable value is reversible by lookup. Under GDPR, it's still personal data.
In practice, teams use a keyed hash (HMAC with a secret key) or a tokenisation service when they need joinable but non-reversible values.


**Data minimisation: does dim_customers actually need name and email for payment analytics? What would you do instead?**
* Rather than keeping plain-text PII inside core analytical dimension (dim_customers) and relying solely on column-level masking, I would remove name and email from dim_customers altogether and isolate them in a dedicated, tightly locked table (dim_customer_pii)

**A customer asks for erasure. List every place their email exists in your project (hint: raw, staging views, marts, snapshots, Parquet files in GCS, the local data/ folder…).**
* raw.customer
* staging.stg_customer
* marts.dim_customer
* GSC bucket payments-data-platform-pz01126-raw.customers.parquet


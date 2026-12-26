# Payments Data Platform

[![CI](https://github.com/pzabinaks/payments-data-platform/actions/workflows/ci.yml/badge.svg?branch=main)](https://github.com/pzabinaks/payments-data-platform/actions/workflows/ci.yml)

An end-to-end data platform for synthetic direct-debit payments and official ECB exchange rates, built with a focus on data quality, reconciliation and reproducibility. It spans a cloud warehouse stack (**GCS, BigQuery, dbt, Airflow, Terraform**) alongside a local streaming lakehouse (**Kafka, PySpark Structured Streaming, Apache Iceberg**). The repository demonstrates production data engineering practices including:
* strict data contracts 
* star-schema dimensional modeling (SCD2)
* streaming deduplication 
* keyless CI/CD via Workload Identity Federation
* column-level PII masking (SHA-256)
* exactly-once Kafka → Iceberg ingestion


## Architecture

```mermaid
flowchart TB
    subgraph Sources["Sources"]
        GEN["Synthetic Payments Generator<br/>(Customers, Mandates, Payments, Events)"]
        FX["Frankfurter / ECB FX API"]
    end

    subgraph GCP["Google Cloud Warehouse (dbt + BigQuery)"]
        GCS["GCS Bucket (raw)"]
        BQ_RAW["BigQuery: raw<br/>(events partitioned by day)"]
        DBT_STG["dbt: staging"]
        DBT_INT["dbt: intermediate"]
        DBT_MRT["dbt: marts & snapshots<br/>(Star Schema, SCD2,<br/>partitioned & clustered facts)"]

        GCS --> BQ_RAW --> DBT_STG --> DBT_INT --> DBT_MRT
    end

    subgraph Orch["Orchestration"]
        AF["Airflow DAG: fx_rates_daily<br/>(API → GCS → BigQuery → dbt)"]
    end

   subgraph Lakehouse["Local Lakehouse (Spark + Iceberg)"]
        PQ["Parquet files"]
        SB["Spark batch"]
        IB["Iceberg: bronze / silver / gold<br/>payments (MERGE, time travel)"]
        PQ --> SB --> IB

        PROD["Kafka producer<br/>(synthetic events)"]
        KAFKA["Kafka: payment_events"]
        SS1["Spark Structured Streaming"]
        EB["Iceberg: bronze.payment_events"]
        SS2["Spark: dedup by event_id<br/>(watermark)"]
        ES["Iceberg: silver.payment_events"]
        PROD --> KAFKA --> SS1 --> EB --> SS2 --> ES
    end

    subgraph Platform["Platform, Governance & CI/CD"]
        TF["Terraform<br/>(GCS, BigQuery, IAM, WIF)"]
        GHA["GitHub Actions CI<br/>(ruff, pytest, dbt build via WIF)"]
        GOV["Data Catalog Policy Tags &<br/>Dynamic PII Masking (SHA-256)"]
    end

    GEN --> GCS
    GEN --> PQ
    FX --> AF
    AF -.-> GCS
    AF -.-> BQ_RAW
    AF -.-> DBT_STG
    TF -.-> GCP
    GHA -.->|"dbt build (WIF)"| GCP
    GOV -.-> DBT_MRT
```

## Components

| Component | What it does | Tech | Where |
| :--- | :--- | :--- | :--- |
| **Core Data Cleaning & Generator** | Profiles raw exports, fixes 9 data quality issues, and generates synthetic payment lifecycles | Python 3.12, pandas, PyArrow, pytest | [`src/payments_data_platform/`](src/payments_data_platform/) |
| **Local SQL Warehouse** | Loads cleaned payments and ECB FX rates into relational tables with constraints and as-of currency conversion joins | PostgreSQL 17, Docker, psycopg3 | [`sql/`](sql/) |
| **Cloud Warehouse & Loaders** | Loads Parquet files from GCS into BigQuery `raw` tables (events partitioned by day) with row-count logging | Google Cloud Storage, BigQuery, Bash (`bq`, `gcloud`) | [`bigquery/`](bigquery/) · [`scripts/`](scripts/) |
| **Analytics Transformations** | Models `staging`, `intermediate`, `marts` (star schema), and SCD2 `snapshots` with data tests and column masking tags | dbt Core (`dbt-bigquery`), SQL | [`transform/`](transform/) · [README](transform/README.md) |
| **Workflow Orchestration** | Runs the daily `fx_rates_daily` pipeline (ECB API → GCS → BigQuery → dbt) with idempotent backfills | Apache Airflow, Python | [`orchestration/`](orchestration/) · [README](orchestration/README.md) |
| **Lakehouse (batch + streaming)** | Batch: Iceberg bronze/silver/gold with MERGE, time travel, compaction, join and skew tuning. Streaming: Kafka payment events → Structured Streaming with watermarks and event_id deduplication into Iceberg. | Apache Kafka, PySpark, Apache Iceberg | [`spark/`](spark/) · [README](spark/README.md) |
| **Infrastructure & Governance** | Provisions GCS buckets, BigQuery datasets, least-privilege IAM, Workload Identity Federation, and PII masking policies | Terraform, GCP IAM, Data Catalog | [`terraform/`](terraform/) · [README](terraform/README.md) |
| **CI/CD Pipelines** | Ruff + pytest on every PR and push to main; keyless dbt build --target ci on PRs that change transform/ | GitHub Actions, `uv`, OIDC / WIF | [`.github/workflows/`](.github/workflows/) · [ci.yml](.github/workflows/ci.yml) · [dbt-ci.yml](.github/workflows/dbt-ci.yml) |



## Key results

| Area | Result | How it's proven |
|---|---|---|
| Data quality | 9 issues found in a 50,600-row legacy export, incl. a silent day/month swap in 15,208 records | one tested function per rule; regression test for the date bug |
| Reconciliation | 50,600 read → 600 duplicates removed → 50,000 written; paid total 4,020,886.99 equal in pandas and PostgreSQL | totals compared to the cent as `Decimal` |
| BigQuery cost | partitioning + clustering cut bytes scanned 22.7 MB → 1.75 MB (−92%) | Results checked in GCP portal - Bytes processed |
| Incremental loads | a CI cost guard exposed an incremental MERGE that had never worked (est. 1.18 GB, over the 1 GB limit); after partitioning the source and making the filter prunable, it runs at 239.6 MiB | dbt CI log; INFORMATION_SCHEMA.JOBS before/after |
| Streaming | exactly-once Kafka → Iceberg ingestion: 1,844 rows = sum of the topic's end offsets, unchanged after a restart; dedup 7,363 → 7,200 rows (0 duplicate event_ids in silver) | restart tests; checkpoint offsets/ file; GROUP BY event_id HAVING count(*) > 1 = 0 |
| Spark | skewed join: max task 9.5 MiB → 2.1 MiB after making AQE's skew rule apply (SortMergeJoin(skew=true)); broadcast vs sort-merge join ~3.5× faster | Spark UI stage metrics; physical plans |
| CI/Governance | keyless CI (no service account keys anywhere); PII columns return raw / masked / denied depending on the caller's grant; CI can tag PII columns but can't read them in the marts | WIF auth in dbt-ci.yml; queries run as three identities |


## Design decisions

- **Explicit date formats, never guessing.** `format="mixed"` with `dayfirst=True` silently swapped
  day and month in ISO dates. Each format is now parsed explicitly and the results combined.
- **Official ECB rates only.** The API blends ~100 sources by default (including weekend rates);
  financial reporting needs the official reference rate, so requests use `providers=ecb`.
- **Data contracts on API responses.** No weekend dates, no duplicates per `(date, base, quote)`, and
  every returned date must fall inside the requested range. The API returns the previous business
  day when a range has no data, so this check matters.
- **Lookback window for rates.** The as-of join needs a rate *before* the first payment (1 January is
  an ECB holiday), so rates are fetched from before the reporting period starts.
- **Money is exact.** Amounts are `numeric(12,2)` in PostgreSQL, never `float`. Reconciliation compares
  as `Decimal` to the cent, and conversions are rounded per transaction, then summed (accounting
  convention).
- **Idempotent loads.** Re-running the rate load updates existing rows (`ON CONFLICT ... DO UPDATE`)
  instead of failing or duplicating them.
- **Keyless CI/CD via Workload Identity Federation.** GitHub Actions authenticates to Google Cloud using short-lived OIDC tokens (`id-token: write` only in the dbt CI workflow) and an `attribute_condition` locked to this repository—eliminating static JSON service account keys, rotation overhead, and long-lived leak risk.
- **One service account per purpose (least privilege).** Ingestion (`pdp-loader`) and CI builds (`pdp-ci`) run under separate identities: `pdp-loader` writes only to the `raw` GCS bucket and `raw` dataset (and sees masked PII), while `pdp-ci` can only read `raw` and build isolated `dbt_ci*` datasets with automatic 24-hour table expiration—neither can touch production `staging`, `marts`, or `snapshots`.
- **Idempotent backfills.** The main pipelines can be re-run safely without duplicating data:
  - **Airflow (`fx_rates_daily`):** Parameterized by `ds` with partition overwrites so re-running any historical date replaces that single partition cleanly.
  - **Spark batch:** Uses Iceberg `overwritePartitions()` and `MERGE INTO` upserts so re-processed slices replace or update existing rows atomically.
  - **Spark streaming:** Combines `checkpointLocation` offset logs with Iceberg's atomic per-batch `epochId` commits for end-to-end exactly-once writes.
- **When incremental models pay off.** 
   - High-volume event logs (`fct_payment_events`) use incremental materialization with monthly partitioning on `event_at` and a `run_query` lookback cutoff so BigQuery prunes historical partitions instead of rescanning the full table, whereas small, slowly changing dimensions (`dim_customers`, `dim_merchants`) stay full-refresh (`table`) where simplicity beats incremental complexity.
   - Incremental isn't automatically cheaper. Before the fix, the MERGE needed an estimated ~1.18 GB, against ~318 MB for a full rebuild, because the source wasn't partitioned and the filter was a subquery.
- **Query-time PII masking—and its `raw` layer limitation.** Data Catalog policy tags (`DEFAULT_MASKING_VALUE` on `name`, `SHA256` on `email`) mask sensitive fields dynamically at query time based on IAM role (`Masked Reader` vs. `Fine-Grained Reader`). However, masking only applies to the tagged `dim_customers` table in marts. `raw.customers` table and the `stg_customers` view and underlying Parquet files in the `raw` GCS bucket still hold plain-text PII—requiring strict bucket-level IAM (`uniform_bucket_level_access`) and data minimization in downstream marts. Any identity with access to `raw` (including `pdp-loader` and `pdp-ci`) can read plain-text PII there. For proper control `raw.customers` have to be tagged as well.
- **Shared CI schema vs. per-PR dataset isolation.** As of now, CI runs target a shared `dbt_ci*` schema set (with automatic 24-hour table expiration via Terraform), which keeps setup simple for a single-author repository. For multi-developer concurrency the production pattern is to isolate runs per pull request (`dbt_ci_pr_<number>` via `env_var()`) paired with GitHub Actions `concurrency` cancellation and post-run dataset cleanup so parallel PRs never collide.


## Project structure

```
payments-data-platform/
├── src/payments_data_platform/  # cleaning rules + synthetic data generator (Python package)
├── tests/                       # pytest: one test per cleaning rule, date regression tests
├── sql/                         # PostgreSQL: tables, star schema, SCD2 merchant dimension, as-of FX join, business queries
├── scripts/                     # Bash loaders: upload to GCS, load BigQuery raw, build local warehouse
├── bigquery/                    # BigQuery SQL: partitioning/clustering tests, reconciliation procedures
├── transform/                   # dbt project (BigQuery)
│   ├── models/                  # staging → intermediate → marts
│   ├── snapshots/               # SCD2 merchant snapshot
│   └── ci/profiles.yml          # keyless CI profile (target: ci)
├── orchestration/               # Airflow 3: fx_rates_daily DAG (separate uv project)
├── spark/                       # PySpark + Iceberg lakehouse, Kafka streaming (separate uv project)
├── terraform/                   # GCP infra: storage, datasets, IAM, WIF, PII taxonomy
├── .github/workflows/           # CI: ruff + pytest; dbt build via WIF
├── docs/                        # data model, Week 1 cleaning details
├── practice/                    # day-by-day exploration scripts (learning log)
├── NOTES.md                     # learning notes and answers per day
├── pyproject.toml / uv.lock     # root Python project, locked dependencies
└── docker-compose.yml           # local PostgreSQL + pgAdmin
```


## How to run

**Prerequisites:** Linux or WSL2, [uv](https://docs.astral.sh/uv/), Docker. For the cloud parts:
a GCP project, `gcloud` and Terraform. For Spark: Java 17.

**Core package, tests and lint**
```bash
uv sync                  # Python 3.12 + locked dependencies
uv run pytest
uv run ruff check .
```

**Local PostgreSQL warehouse**
```bash
cp .env.example .env     # set your own passwords
docker compose up -d --wait
./scripts/build_warehouse.sh
```
Week 1 pipeline steps (cleaning, FX extraction, loading): see [docs/week1_cleaning.md](docs/week1_cleaning.md).

**Cloud warehouse (GCP)**
1. Infrastructure: see [terraform/README.md](terraform/README.md)
2. Generate and load raw data:
   ```bash
   uv run python src/payments_data_platform/generator.py   # writes Parquet to data/raw/domain/
   ./scripts/upload_files_to_gcs.sh                         # local Parquet → GCS bucket
   ./scripts/load_bigquery.sh                               # GCS → BigQuery raw (events partitioned)
   ```
3. Transformations: see [transform/README.md](transform/README.md)
4. Orchestration: see [orchestration/README.md](orchestration/README.md)

**Lakehouse (Spark, Iceberg, Kafka):** see [spark/README.md](spark/README.md)


## Tech stack

- **Languages & Core:** Python 3.12 · SQL · Bash · pandas · PyArrow / Parquet · requests · psycopg 3
- **Cloud Warehouse & Governance:** Google Cloud Storage · BigQuery · dbt Core 1.12 (`dbt-bigquery`) · Data Catalog (Policy Tags & PII Masking)
- **Streaming & Lakehouse:** Apache Kafka 4.4 (KRaft) · PySpark 4.1 (Structured Streaming & Batch) · Apache Iceberg 1.12
- **Orchestration:** Apache Airflow 3 (3.4)
- **Local warehouse & containers:** PostgreSQL 17 · Docker / Docker Compose
- **Infrastructure, CI/CD & Tooling:** Terraform · GitHub Actions (OIDC / WIF) · pytest · ruff · uv · Git




## Roadmap

- [x] Python foundations: files, APIs, PostgreSQL, tests, linting, logging
- [x] SQL → pandas translations (aggregates, window functions, as-of joins)
- [x] Payments domain generator (mandates, failures, retries, late-arriving updates)
- [x] Dimensional model: star schema, slowly changing dimensions (SCD2)
- [x] Google Cloud: Cloud Storage, BigQuery (partitioning, clustering), Terraform
- [x] dbt: staging and mart models with tests and documentation
- [x] Airflow: scheduled, idempotent pipeline with backfills
- [x] PySpark, Spark performance tuning
- [x] Apache Kafka, Spark Structured Streaming
- [x] CI with GitHub Actions; data governance (PII masking)
- [ ] Per-PR CI datasets (dbt_ci_pr_<number>), with cleanup
- [ ] Tag raw.customers too; CI with masked access only
- [ ] Airflow DagBag import test in CI
- [ ] terraform fmt / validate in CI
- [ ] Bucket name and project from config instead of hard-coded in the scripts
- [ ] AWS: the same platform patterns (S3, Glue, Redshift/Athena), plus the DEA-C01 certification
- [ ] ML/AI on top: payment-failure prediction (BigQuery ML), LLM-based classification

## Author

**Peteris Zabinaks**: 15+ years of data migration, data quality and database engineering
(Oracle, PostgreSQL) in financial services and telecom, now working on modern data engineering.

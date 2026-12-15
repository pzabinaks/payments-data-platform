# Payment handling project documentation



### What is it:

A local PySpark lakehouse project that ingests and transforms direct-debit payment data (payments and mandates) through Bronze, Silver, and Gold medallion layers using Apache Iceberg. Built to practice Spark SQL, DataFrame transformations, hidden partitioning, deduplication, time travel, and query optimization.

## Setup

| What | Version / value | Why |
|---|---|---|
| Java | **17** (e.g. `openjdk-17-jdk-headless` in WSL) | Spark runs on the JVM; PySpark is only the Python client |
| Python / uv | 3.12, separate uv project (`--no-workspace`) | keeps Spark deps out of the root and orchestration envs |
| PySpark | **4.1.x** (pinned `>=4.1,<4.2`) | must match the Iceberg runtime build; 4.3 failed with the 4.1 runtime |
| Iceberg | `iceberg-spark-runtime-4.1_2.13:1.12.0` | `4.1` = Spark version, `2.13` = Scala version, `1.12.0` = Iceberg |
| Catalog | `lake`, type `hadoop`, warehouse `spark/lake/warehouse` | file-based catalog, no metastore needed locally |

```bash
cd spark
uv sync
uv run python s2_iceberg_setup.py      # creates namespaces bronze / silver / gold
```


- The first run downloads the Iceberg jar via `spark.jars.packages` (needs internet once, then it's cached in `~/.ivy2`).
- `common.py` → `get_spark(app_name)` holds all the config: `local[*]`, session timezone **UTC**, Iceberg extensions, the `lake` catalog.
- `spark/lake/` is **gitignored**: tables are rebuilt by the scripts.
- Spark UI: http://localhost:4040. It's only alive while the script runs, so scripts end with `input()` to keep it open.

## Scripts

| Day | Scripts | Topic |
|---|---|---|
| S1 | `s1_*` | DataFrame vs SQL, lazy evaluation, partitions, AQE, Hive-style `partitionBy` |
| S2 | `s2_*` | Iceberg setup, hidden partitioning, silver (explicit DDL), MERGE + time travel, gold + reconciliation |
| S3 | `s3_*` | Maintenance (compaction / expire), small files, join strategies, skew, caching |

## My Spark discoveries

- **Versions must line up:** Spark ↔ Iceberg runtime ↔ Scala. A mismatch fails at session start or at the first Iceberg call.
- **`NOT NULL` needs explicit DDL.** `createOrReplace()`/CTAS takes the DataFrame schema (all nullable), and Iceberg can't add `NOT NULL` later.
- **Procedures need the catalog prefix:** `CALL lake.system.rewrite_data_files(table => 'lake.silver.payments')`.
- **`TIMESTAMP AS OF` uses the session timezone (UTC)**, not local Riga time.
- **MERGE source must be deterministic.** Materialize it (`localCheckpoint()`) if it uses `LIMIT`/`rand()`, or MERGE can fail or match differently.
- **Benchmarks:** warm up first (JIT, first file open). Time only the action (`noop` write), not the transformation definitions. Compare runs in the same order.
- **Verify optimizations in the plan:** e.g. AQE skew handling only applies if `SortMergeJoin(skew=true)` appears in the final plan.
- Local `hadoop` catalog relies on atomic file rename. On S3 you need a real catalog (Glue, REST, Nessie).


Kafka
uv add pyarrow
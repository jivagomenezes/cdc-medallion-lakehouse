# Runbook — local track ($0)

Every command below was actually run end-to-end while building this repo (not just written and assumed to work). Expected output is shown so you can tell quickly if something's off.

## Prerequisites

- Docker Desktop (running)
- Java 17 (`brew install openjdk@17` on macOS) — PySpark needs a JVM
- [`uv`](https://docs.astral.sh/uv/) for Python dependency management
- `curl`

Set `JAVA_HOME` before running any Python commands (add this to your shell profile so you don't have to repeat it):
```bash
export JAVA_HOME="/opt/homebrew/opt/openjdk@17/libexec/openjdk.jdk/Contents/Home"   # macOS/Homebrew path
```

Install Python dependencies (creates `.venv`, pins Python 3.11):
```bash
uv python pin 3.11
uv sync --extra dev
```

## 1. Start the stack and register CDC

```bash
make up
```
This starts Postgres (with `wal_level=logical`), Redpanda (Kafka API), and Kafka Connect (Debezium), waits for Kafka Connect's REST API, then registers the Debezium PostgreSQL connector. Confirm it's actually running:
```bash
curl -s http://localhost:8083/connectors/meridian-postgres-connector/status
# {"name":"meridian-postgres-connector","connector":{"state":"RUNNING",...},"tasks":[{"id":0,"state":"RUNNING",...}]}
```

## 2. Seed synthetic data and watch CDC capture it

```bash
make seed      # populates branches/advisors/customers/accounts/notes
```
Each insert becomes a Kafka message. List the topics Debezium created (one per table):
```bash
docker exec meridian-redpanda rpk topic list
```
Look at one raw event:
```bash
docker exec meridian-redpanda rpk topic consume meridian.public.customers -n 1
```
Notice `birth_date` is a small integer, not a date string — see [ADR 0001](adr/0001-debezium-vs-vendor-cdc.md) for why (Debezium encodes Postgres `DATE` as days-since-epoch).

Now apply random changes and confirm Debezium captures `op: "u"` (update) events, not just `op: "c"` (create):
```bash
make mutate
```

## 3. Run the pipeline for a business date

```bash
make pipeline DATE=$(date +%Y-%m-%d)
```
This runs, in order: `ingestion_start` (Kafka → Bronze), `archive_start` (Bronze → Silver), `compute_start` (Silver → Gold, driven by `specs/business/*.yaml`). Expected tail of output:
```
DIM_ADVISOR: 10 rows
DIM_BRANCH: 5 rows
DIM_CUSTOMER: 200 rows
FCT_COMMERCIAL_NOTES: 129 rows
```
(Row counts will differ if you changed `--customers` in `make seed`.)

Inspect a Gold table directly:
```bash
uv run python -c "
from jobs.spark_session import get_spark
spark = get_spark('explore')
spark.read.format('delta').load('data/gold/dim_customer').show(5, truncate=40)
"
```

Check the observability log — this is what a downstream job would query before trusting a table for a date:
```bash
uv run python -c "
from jobs.spark_session import get_spark
spark = get_spark('explore')
spark.read.format('delta').load('data/context_log').orderBy('table_name').show(truncate=60)
"
```

## 4. Generate the security SQL from the same specs

```bash
make generate-security
cat security/generated/dim_customer_unity_catalog.sql
```
This is generated straight from `specs/business/dim_customer.yaml`'s `security_policy` / `security_masking` keys — nothing here is hand-written per table.

## 5. Validate specs (the CI quality gate) and run tests

```bash
make validate   # exits non-zero if a spec has an error-level issue
make test        # pytest: spec parsing, validator, context log (real Spark+Delta), security SQL generation
```

## 6. Re-run for a different date, or just some tables

```bash
make archive DATE=2026-01-15
make compute DATE=2026-01-15
uv run python -m jobs.compute_start --business-date 2026-01-15 --table DIM_CUSTOMER
```
Re-running the same date is safe — each write only replaces that date's partition (`replaceWhere`), never the whole table.

## 7. Tear down

```bash
make down   # stops and removes containers + the Postgres volume
rm -rf data # local Bronze/Silver/Gold/checkpoints/context_log
```

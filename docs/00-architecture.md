# Architecture

## The pipeline, end to end

```
PostgreSQL (wal_level=logical)
   │  logical replication (WAL)
   ▼
Debezium (Kafka Connect, PostgresConnector, pgoutput plugin)
   │  one Kafka topic per source table, one JSON event per row change
   ▼
Redpanda (Kafka API-compatible event bus)
   │
   ▼
Bronze  -- Spark Structured Streaming, jobs/ingestion_start.py
   │  raw, byte-for-byte, immutable, partitioned by (source_table, kafka_date)
   ▼
Silver  -- Spark batch, jobs/archive_start.py
   │  typed, deduplicated ("conflation"), one full snapshot per business date
   ▼
Gold    -- Spark batch + YAML specs, engine/run_compute.py + specs/business/*.yaml
   │  business-modeled, joined, row-filtered & column-masked (policy generated
   │  from the same YAML), one full snapshot per business date
   ▼
(serving layer -- Databricks SQL Warehouse in the Azure track; a Spark SQL
 view locally, see security/generated/*_local.sql)
```

A `context_log` Delta table records `SUCCESS` / `FAILURE` + row count for every (table, business_date) run — see `engine/context_log.py`. Nothing downstream trusts a table for a given date until that row says `SUCCESS`.

## Why four layers instead of two

The temptation, especially on a toy project, is to go straight from "raw event" to "BI-ready table" in one transformation. That collapses two very different failure modes into one: a bug in *decoding* CDC events (wrong type, dropped field) is indistinguishable from a bug in *business logic* (wrong join, wrong filter) if there's only one layer to inspect.

Splitting Bronze/Silver/Gold means each layer has one job and one blast radius:
- **Bronze** never changes shape and is never rewritten — it's the thing you replay from if anything downstream turns out wrong. Storage is cheap; being unable to reconstruct history is not.
- **Silver** is where "what does a row actually mean" gets decided once (types, dedup, current-state-as-of-the-day) — every Gold table built on top inherits that decision for free instead of re-deciding it.
- **Gold** is where business meaning gets added, and it's the only layer a non-engineer (an analyst who knows SQL) should ever need to touch, via the YAML specs.

## Why a daily full-snapshot model, not incremental upserts

Every Gold (and Silver) write replaces exactly one `dt_business` partition (`option("replaceWhere", "DT_BUSINESS = '...'")`), rather than incrementally upserting rows. This is a deliberate simplicity trade: a full snapshot per day is trivially idempotent (re-run the same date, get the same result, no merge logic to get wrong), trivially auditable ("what did the data look like on date X" is just "read that partition"), and requires no SCD (Slowly Changing Dimension) machinery. The cost is storage — the same customer row exists once per day it was processed — which is the correct trade when storage is orders of magnitude cheaper than the engineering cost of getting incremental-merge edge cases wrong in a security-sensitive pipeline.

## Why the YAML spec engine (`engine/`) instead of hand-written Spark code per table

Every Gold table is one YAML file with four things in it: which columns it produces, which Silver (or other Gold) tables it reads, the Spark SQL that builds it, and who's allowed to see which rows/columns. `engine/run_compute.py` is a generic interpreter for that file: register the parents as temp views, run the SQL, write the partition, log the result. Adding a table is a YAML change, not a Python change — which means it can go through a lighter review process, and `engine/validator.py` can catch a whole class of mistakes (masked column that doesn't exist, primary key referencing an undeclared column) automatically instead of relying on a reviewer to notice.

See [ADR 0003](adr/0003-yaml-spec-engine-vs-dbt-vs-dlt.md) for why this isn't just done in dbt or Delta Live Tables outright.

## Security as a byproduct of the same spec, not a separate system

`security/generate_policies.py` reads the exact same `security_policy` / `security_masking` keys that `engine/run_compute.py` reads to build the table. There is exactly one place that says "advisors only see customers in `advisor_customer_access`" and exactly one place that says "`NATIONAL_ID` is PII" — everything else (the local Spark SQL view, the Unity Catalog row filter + column mask SQL for the Azure track) is generated from it. The alternative — defining the access rule once in the pipeline and again in the BI layer — is how those two definitions quietly drift apart over time.

## Mapping to the Azure Databricks track

| Local (this repo, today) | Azure track (documented, see [docs/02-runbook-azure.md](02-runbook-azure.md)) |
|---|---|
| PostgreSQL (WAL) | — (kept as-is; Postgres is the "source system" in both tracks) |
| Debezium → Redpanda | Debezium → **Azure Event Hubs** (Kafka-compatible endpoint — same Spark code, only `bootstrap.servers` changes) |
| Local filesystem Delta tables | **ADLS Gen2** |
| Spark local mode | **Databricks** job clusters |
| No catalog (raw paths) | **Unity Catalog** (3-level namespace, native row filters / column masks) |
| `engine/run_compute.py` interpreting YAML | Same engine, optionally compared against **Delta Live Tables** and **dbt-databricks** implementations of the same tables |
| Manual `make pipeline` | **Databricks Workflows**, deployed via **Databricks Asset Bundles** |
| `security/generated/*_local.sql` (Spark views) | `security/generated/*_unity_catalog.sql` (already generated — just needs a real Unity Catalog to run against) |

The point of building it this way is that the swap is mechanical, not a rewrite — which is itself the argument for this architecture: the same pipeline logic works whether the event bus is a laptop's Docker container or Azure Event Hubs.

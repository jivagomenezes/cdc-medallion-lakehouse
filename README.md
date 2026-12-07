<title>CDC Medallion Lakehouse</title>

# CDC Medallion Lakehouse

A CDC-driven medallion lakehouse, built end-to-end: a synthetic wealth-management CRM in Postgres, captured with **real Debezium CDC** (not simulated), streamed through **Kafka** (Redpanda), landed and transformed through **Bronze → Silver → Gold** with **Spark + Delta Lake**, with a Gold layer driven by declarative YAML table specs — a single-source-of-truth pattern (schema + transformation SQL + row-level security + column masking, all in one file) that is common in enterprise CDC lakehouses.

There is also a documented, cost-capped path to run the same pattern on **Azure Databricks** (Unity Catalog, Delta Live Tables, Databricks Workflows, Asset Bundles) — see [docs/02-runbook-azure.md](docs/02-runbook-azure.md).

> **Why this exists:** this is a personal learning project that builds, on a synthetic domain, the kind of architecture regulated companies use for change data capture: log-based CDC → Kafka → Spark → a governed lakehouse, with a path to Azure Databricks. Everything here is original, and all data is invented and generated with [Faker](https://faker.readthedocs.io/). The goal is to actually run the concepts, not just describe them: real WAL-based CDC, real schema drift, real idempotent re-runs, real row-level security generated from a single YAML source of truth.

## Architecture

```mermaid
flowchart LR
    subgraph Source["Operational source"]
        PG[(PostgreSQL\nwal_level=logical)]
    end
    subgraph CDC["Change Data Capture"]
        DBZ[Debezium\nKafka Connect]
    end
    subgraph Bus["Event bus"]
        RP[Redpanda\nKafka API]
    end
    subgraph Spark["Spark + Delta Lake"]
        BR[Bronze\nraw, immutable]
        SI[Silver\ntyped, deduped, daily snapshot]
        GO[Gold\nYAML-spec driven]
    end
    CL[(run_log\nSUCCESS/FAILURE per table x date)]

    PG -- WAL --> DBZ -- Avro/JSON events --> RP
    RP -- readStream --> BR
    BR -- silver_build.py --> SI
    SI -- gold_build.py + specs/*.yaml --> GO
    GO -.-> CL
    SI -.-> CL
```

Full write-up: [docs/00-architecture.md](docs/00-architecture.md). Design rationale for every non-obvious choice: [docs/adr/](docs/adr/).

## What's real here (and what's a stand-in)

| Component | This repo | Typical enterprise equivalent | Why the swap |
|---|---|---|---|
| Source DB | PostgreSQL | Commercial RDBMS (Oracle, SQL Server, DB2) | Free, and its WAL-based logical replication is a fair stand-in for reading a transaction log |
| CDC engine | **Debezium** (real, WAL-based, open source) | Licensed log-based replication product | Same mechanism (transaction-log tailing), zero license cost — see [ADR 0001](docs/adr/0001-debezium-vs-vendor-cdc.md) |
| Event bus | Redpanda (Kafka API-compatible) | Apache Kafka / Azure Event Hubs | Single container, no JVM/ZooKeeper, same wire protocol |
| Table format | Delta Lake | Apache Iceberg or Delta Lake | This repo targets Databricks specifically — see [ADR 0002](docs/adr/0002-delta-lake-vs-iceberg.md) |
| Gold layer engine | Custom YAML-spec runner (this repo, MIT) | dbt, Delta Live Tables or an in-house framework | Shows the declarative-spec pattern from the inside — see [ADR 0003](docs/adr/0003-yaml-spec-engine-vs-dbt-vs-dlt.md) |
| Cloud governance | Unity Catalog (Azure track, documented) | Separate tools for access policies, lineage and database-level row security | One catalog for permissions, row filters, masks and lineage |

## Repository layout

```
seed/            synthetic data generator (Faker) + Postgres schema
specs/gold/      YAML table specs — the Gold layer's single source of truth
engine/          spec parser, validator (CI quality gate), run log, compute runner
jobs/            Spark entry points: bronze_ingest / silver_build / gold_build
security/        row-filter & column-mask SQL generated from the same specs
docs/            architecture write-up, ADRs, runbooks
infra/terraform/ Azure Databricks + Unity Catalog + Event Hubs (documented next-phase track)
dbt/, dlt_pipelines/   comparison implementations of a few Gold tables (next-phase track)
```

## Quick start (local, $0)

```bash
make up        # postgres + debezium + redpanda, then registers the CDC connector
make seed      # populate the synthetic CRM
make validate  # lint the YAML specs (this is also the CI gate)
make pipeline DATE=2026-01-16   # bronze -> silver -> gold for one business date
make test
```

Full walkthrough, including how to watch a raw Postgres `UPDATE` turn into a Kafka message: [docs/01-runbook-local.md](docs/01-runbook-local.md).

## Status

- [x] Local track (Postgres → Debezium → Redpanda → Spark/Delta Bronze-Silver-Gold, YAML-driven, run log, pytest, CI validation gate)
- [ ] Azure track (Terraform for Databricks Premium + Unity Catalog + Event Hubs; DLT and dbt-databricks comparison; Databricks Asset Bundles) — scoped in [docs/02-runbook-azure.md](docs/02-runbook-azure.md), built incrementally in cost-capped sessions

## License

MIT — see [LICENSE](LICENSE). All data is synthetic.

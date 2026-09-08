# ADR 0001 — Debezium (not a simulated event generator) as the CDC engine

## Status
Accepted.

## Context
Production CDC lakehouses in regulated environments often use an enterprise replication product (e.g. Qlik Replicate / Attunity) to tail a source database's transaction log and publish change events. Those products are licensed and not something a personal project can reasonably run. The easy way out is to skip real CDC entirely — write a Python script that fabricates "change events" directly into Kafka. That would technically produce data in the right shape, but it would teach nothing about the actual hard part of CDC: reading a live transaction log correctly.

## Decision
Use **Debezium**'s PostgreSQL connector, running in real Kafka Connect, reading PostgreSQL's write-ahead log (WAL) via **logical replication** (`wal_level=logical`, a `pgoutput` publication). This is genuine transaction-log-based CDC — the same mechanism an enterprise product uses, just against an open-source source database with an open-source connector, and it is the specific open-source alternative already used as the reference comparison for CDC tooling in this project's own study notes.

## Consequences
- **What this buys:** real behavior to reason about — initial snapshot vs. streaming changes, `before`/`after` row images, exactly the semantic-type quirks that trip people up in production (see below), a REST API to register/monitor a live connector, and a genuine "if I kill Kafka Connect and restart it, does it resume correctly" story to have lived through, not just read about.
- **Concrete quirk this surfaced (and that the code now handles deliberately, not by accident):** Debezium encodes a Postgres `DATE` column as an `io.debezium.time.Date` — a **plain integer**, days since 1970-01-01 — not an ISO date string. A `TIMESTAMPTZ` column, by contrast, comes through as an ISO-8601 string (`io.debezium.time.ZonedTimestamp`). Missing this distinction is a classic first-CDC-pipeline bug: dates silently become small integers instead of erroring loudly. `jobs/schemas.py` types those columns as `IntegerType` on purpose and `jobs/archive_start.py` converts them explicitly (`date_add(DATE'1970-01-01', ...)`) rather than trusting a generic cast.
- **Transport format — JSON, not Avro, locally:** the production system this mirrors uses Avro + Schema Registry end to end for compactness and schema evolution. Wiring Debezium to emit Avro against Redpanda's (Confluent-API-compatible) Schema Registry requires an extra converter plugin that isn't part of the base `debezium/connect` image and adds a real chance of a broken first run for anyone cloning this repo. The local track therefore uses Debezium's plain JSON converter (`schemas.enable=false`) with an explicit Spark `StructType` per table (`jobs/schemas.py`) instead of trusting an embedded schema. This is a conscious simplification, not an oversight — the Azure track (`docs/02-runbook-azure.md`) is where Avro + Schema Registry gets wired back in against Event Hubs' built-in registry, which is the more natural place to pay for that complexity.
- **What this does NOT buy:** Debezium's PostgreSQL connector is not a drop-in stand-in for how Qlik Replicate talks to DB2 specifically — different source database, different log format, different connector internals. The *pattern* (read the log, don't poll the table) is the transferable part, not the specific tool.

## Alternatives considered
- **Hand-rolled Python producer publishing fabricated events directly to Kafka.** Rejected: teaches the target data shape but nothing about actually capturing changes, and would misrepresent real experience if described that way in an interview.
- **Debezium with Avro/Schema Registry from day one.** Deferred to the Azure track, not rejected — see the transport-format note above.

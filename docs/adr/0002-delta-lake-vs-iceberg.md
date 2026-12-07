# ADR 0002 — Delta Lake (not Iceberg) as the table format

## Status
Accepted.

## Context
Both Apache Iceberg and Delta Lake solve the same underlying problem — ACID writes, time travel, and schema evolution on top of Parquet files sitting in object storage / a distributed filesystem, instead of plain unmanaged Parquet. A production lakehouse running across multiple query engines (Spark, Trino, Flink, Snowflake) usually leans Iceberg specifically *because* it's engine-agnostic and not controlled by any single vendor.

## Decision
Use **Delta Lake** for every table in this project (Bronze, Silver, Gold, run log), on the open-source `delta-spark` package running locally, with a documented path to Unity Catalog + Databricks Runtime in the Azure track.

## Rationale
This project's stated purpose is to get real, hands-on fluency with the **Databricks** platform specifically — Unity Catalog, Delta Live Tables, Photon, Liquid Clustering, Databricks Asset Bundles. All of those are built around Delta Lake as the native table format. Choosing Iceberg here would mean either running Databricks against Iceberg via UniForm (extra moving part, and the thing being learned is Delta-native tooling anyway) or not being able to use Unity Catalog's native features at all. Since the goal is depth on one platform rather than portability across many, Delta Lake is the fewer-surprises choice — and it's the main point where this project departs from a typical multi-engine, on-prem lakehouse, which would more often pick Iceberg for engine neutrality.

## Consequences
- Every `DeltaTable.isDeltaTable(...)` / `.option("replaceWhere", ...)` idiom used throughout `engine/` and `jobs/` is Delta-specific API, not portable to Iceberg without a rewrite of the write path.
- The interview-relevant trade-off knowledge (Iceberg vs. Delta: metadata layout, Deletion Vectors, UniForm, who created each and why) still matters here — the choice made *here* being Delta doesn't mean not understanding Iceberg; it means understanding both well enough to pick correctly for the goal at hand.

## Alternatives considered
- **Apache Iceberg**, the usual pick for multi-engine on-prem lakehouses. Rejected for this project specifically because the stated goal is Databricks-native fluency, and Iceberg-on-Databricks is a worse path to that than Delta-on-Databricks.
- **Plain Parquet, no table format.** Rejected outright — no ACID guarantees, no safe concurrent writers, no time travel; the exact problems both Iceberg and Delta exist to solve.

# Runbook — Azure track (roadmap, not yet built)

Status: **planned, not implemented**. This document is the scope and cost guardrails for the next phase; `infra/terraform/`, `dbt/`, `dlt_pipelines/` and `orchestration/databricks_bundle/` are still empty. Track this phase with the `wayfinder` skill (multi-session project mapping) once available in a new session.

## Budget approach (revised — do not rely on the Azure free trial)

The Azure "Free Trial" offer is designed to expire: ~30 days or until the one-time credit runs out, whichever comes first, after which resources become inaccessible until you upgrade. That's a bad foundation for something meant to be picked up and put down over months.

Instead:
1. **Use a normal Pay-As-You-Go subscription**, not the Free Trial product. No forced expiry.
2. **Set an Azure Cost Management budget with alerts** at 50% / 80% / 100% of a low monthly ceiling (target: **US$10-15/month**) — configured *before* provisioning anything.
3. **Prefer serverless/consumption pricing everywhere possible**: Databricks Serverless SQL Warehouse (scales to zero), Event Hubs Basic tier, ADLS Gen2 (a few MB of synthetic data costs cents/month). Idle cost should trend toward zero, not sit at a fixed monthly minimum.
4. **Discipline via Terraform, split into "expensive" and "cheap" modules**: anything billed by the hour (clusters, SQL Warehouses, DLT pipeline compute) gets `terraform destroy`'d at the end of every study session. Anything that costs pennies sitting idle (the workspace itself, the Unity Catalog metastore, ADLS storage) can stay provisioned between sessions so you're not re-doing setup from scratch every time.

## Scope (what gets built here)

| Piece | Purpose |
|---|---|
| `infra/terraform/` | Resource group, Azure Databricks workspace (**Premium** SKU — required for Unity Catalog), ADLS Gen2, Event Hubs (Kafka-compatible endpoint), Unity Catalog metastore + catalog. Split into always-on and per-session modules per the budget approach above. |
| Event Hubs swap | Point `jobs/ingestion_start.py` at the Event Hubs Kafka endpoint instead of Redpanda — should be a `--bootstrap-servers` + SASL config change, no code change. This is the concrete test of the "zero code change" claim in `docs/00-architecture.md`. |
| Unity Catalog | Run the already-generated `security/generated/*_unity_catalog.sql` files for real, against real Unity Catalog row filters and column masks. |
| `dlt_pipelines/` | Re-implement 2-3 Gold tables (e.g. `DIM_CUSTOMER`, `FCT_COMMERCIAL_NOTES`) as Delta Live Tables, with `@dlt.expect` data-quality rules. |
| `dbt/` | Re-implement the same 2-3 tables with `dbt-databricks`. |
| `orchestration/databricks_bundle/` | `databricks.yml` + job definitions, deployed via `databricks bundle deploy`. GitHub Actions workflow to validate/deploy on push. |
| Databricks Workflows | Orchestrate archive → compute (→ DLT/dbt comparison tasks) as a real scheduled job, not a `make pipeline` shell command. |

See [ADR 0002](adr/0002-delta-lake-vs-iceberg.md) and [ADR 0003](adr/0003-yaml-spec-engine-vs-dbt-vs-dlt.md) for why Delta Lake and a three-way DLT/dbt/custom-engine comparison were chosen ahead of time.

## Session checklist (once `infra/terraform/` exists)

1. `terraform apply` the compute-bearing modules (cluster/SQL Warehouse/DLT pipeline).
2. Do the planned exercise for that session.
3. `terraform destroy` the same modules — **before** ending the session, not "later."
4. Check the Cost Management budget alert hasn't fired.

## Not yet decided

- Exact Terraform module split (which resources are "always-on" vs. "per-session") — first thing to design when this phase starts.
- Whether Event Hubs Standard tier (needed for Kafka Connect-style consumer groups at higher throughput) is worth it over Basic for this project's tiny volume — likely not; revisit if Basic's throughput unit limits actually bite.

# Runbook — Azure track (roadmap, not yet built)

Status: **planned, not implemented**. This document is the scope and cost guardrails for the next phase; `infra/terraform/`, `dbt/`, `dlt_pipelines/` and `orchestration/databricks_bundle/` are still empty. Track this phase with the `wayfinder` skill (multi-session project mapping) once available in a new session.

## Budget approach

**The default, for at least the first ~3 months, is US$0** — the local track (already built) is the primary way to practice. The Azure track only gets turned on for occasional, deliberate sessions, and even then the hard ceiling is **US$3 total**, not per month. If a session is about to cross that line, stop and tear down rather than "finish the exercise first."

1. **Either the Azure Free Trial or a Pay-As-You-Go subscription is fine** — the trial's free credit is real money saved, and for short bounded sessions (not something meant to stay up continuously) the trial's eventual expiry/lock-out is an acceptable trade, not a blocker. Don't over-engineer around avoiding it.
2. **Set an Azure Cost Management budget with alerts** at 50% / 80% / 100% of **US$3** — configured *before* provisioning anything, regardless of which subscription type is used.
3. **Prefer serverless/consumption pricing everywhere possible**: Databricks Serverless SQL Warehouse (scales to zero), Event Hubs Basic tier, ADLS Gen2 (a few MB of synthetic data costs cents/month). Idle cost should trend toward zero, not sit at a fixed minimum.
4. **Discipline via Terraform, split into "expensive" and "cheap" modules**: anything billed by the hour (clusters, SQL Warehouses, DLT pipeline compute) gets `terraform destroy`'d at the end of every study session — no exceptions, since there's no monthly buffer to absorb a forgotten cluster. Anything that costs pennies sitting idle (the workspace itself, the Unity Catalog metastore, ADLS storage) can stay provisioned between sessions so setup isn't redone from scratch every time — but if the trial is being used and it's approaching expiry, expect to lose even that and be fine re-provisioning later.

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

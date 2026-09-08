# Delta Live Tables (planned — Azure track)

Not yet implemented. Scope: re-implement `DIM_CUSTOMER` and `FCT_COMMERCIAL_NOTES` (see `specs/business/`) as `@dlt.table` definitions with `@dlt.expect` data-quality rules, to compare against both the custom YAML-spec engine (`engine/`) and dbt-databricks (`dbt/`) from lived experience. DLT pipelines only run inside a Databricks workspace, so this is Azure-track-only by nature.

See [docs/02-runbook-azure.md](../docs/02-runbook-azure.md) and [ADR 0003](../docs/adr/0003-yaml-spec-engine-vs-dbt-vs-dlt.md).

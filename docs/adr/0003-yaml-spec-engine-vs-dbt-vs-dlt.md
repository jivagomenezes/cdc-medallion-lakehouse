# ADR 0003 — A custom YAML-spec engine for Gold, with dbt and DLT as planned comparisons

## Status
Accepted for the local track. `dbt/` and `dlt_pipelines/` comparisons are planned (Azure track, not yet built) — see `docs/02-runbook-azure.md`.

## Context
There are at least three reasonable ways to build a declarative Gold layer on top of Spark/Databricks:

1. **A custom interpreter** that reads a declarative spec (this repo's `specs/gold/*.yaml`) and executes it — a pattern many teams build in-house.
2. **dbt** (or `dbt-databricks`): SQL models in a `models/` directory, with `schema.yml` for tests and docs, run via `dbt run` / `dbt test`.
3. **Delta Live Tables (DLT)**: Python/SQL functions decorated with `@dlt.table`, with `@dlt.expect` for data-quality rules, run as a managed Databricks pipeline with automatic dependency inference and lineage.

## Decision
Build the custom engine first (this is what's implemented in `engine/` and exercised locally). Implement a handful of the same Gold tables again in both dbt-databricks and DLT once the Azure track exists, specifically to be able to compare them from lived experience rather than from documentation.

## Rationale
Building the engine by hand is the best way to understand what dbt and DLT automate, so it comes first. It's also the only one of the three options that includes, natively, the exact same YAML file driving three DDL-adjacent generated artifacts: Delta table schema (nothing to generate — Spark infers it from the `SELECT`), the Silver→Gold transformation, and the row filter / column mask SQL (`security/generate_policies.py`) — this single-source-of-truth pattern for schema + logic + security is the specific thing worth having real hands on.

dbt and DLT are not being skipped, only sequenced second: they solve real problems the custom engine deliberately doesn't (dbt: testing, documentation site, macros, portability across warehouses; DLT: automatic dependency-graph inference, managed streaming tables, a data-quality dashboard built into the Databricks UI) — and having implemented the same three or four tables in all three approaches is a substantially stronger interview answer to "DLT vs. dbt, which would you pick and why" than having read the comparison.

## Consequences
- The custom engine is intentionally not trying to be a general-purpose framework: no macro system, no built-in test framework, no lineage UI. `engine/validator.py` is a deliberately small stand-in for "the kind of quality gate dbt and DLT give you for free."
- Two more implementations of overlapping logic (`dbt/`, `dlt_pipelines/`) is duplication by design, not an oversight — the entire point of building it three ways is the comparison, not picking a winner and deleting the other two.

## Alternatives considered
- **dbt-databricks only, skip the custom engine.** Rejected: it would hide the declarative spec → generated schema + transform + security pattern behind a framework, and understanding that pattern from the inside is the point of this project.
- **DLT only.** Rejected for the same reason, plus DLT pipelines aren't runnable outside a Databricks workspace, which would make the local, $0 track impossible.

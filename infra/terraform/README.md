# Terraform (planned — Azure track)

Not yet implemented. Scope: resource group, Azure Databricks workspace (Premium SKU, for Unity Catalog), ADLS Gen2, Event Hubs (Kafka-compatible endpoint), Unity Catalog metastore + catalog — split into "always-on" (cheap to leave provisioned) and "per-session" (destroyed after every study session) modules.

Read [docs/02-runbook-azure.md](../../docs/02-runbook-azure.md) before writing any `.tf` here — it documents the budget guardrails (Pay-As-You-Go, not Free Trial; cost alerts; serverless-first) this module split exists to enforce.

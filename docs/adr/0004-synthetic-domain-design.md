# ADR 0004 — A synthetic wealth-management CRM domain ("Meridian Wealth")

## Status
Accepted.

## Context
This project builds a CDC lakehouse architecture of the kind used in regulated industries such as banking, so it needs a domain that feels realistic without using any real data. At the same time, a domain that's too simple (e.g. a generic "orders and products" e-commerce toy dataset) wouldn't exercise the parts of the architecture that make it interesting: row-level security keyed on a relationship (not just "user owns row"), column masking on PII, and a join-heavy Gold layer.

## Decision
Invent **"Meridian Wealth"**, a fictional wealth-management bank, with a small CRM-shaped schema: `branches`, `advisors`, `customers` (with PII: `national_id`, `email`, `phone`), `accounts`, `commercial_notes` (advisor interaction log), and an `advisor_customer_access` grant table. All rows are generated with [Faker](https://faker.readthedocs.io/) (seeded, so runs are reproducible) — nothing here identifies a real person, bank, or institution.

## Rationale
This shape is the minimum needed to exercise every interesting part of the architecture honestly:
- **Row-level security keyed on a relationship, not row ownership** — an advisor sees a customer's data because `advisor_customer_access` grants it (including a "covering advisor" case, ~15% of customers), which is a materially harder and more realistic RLS rule than "you see rows where `user_id = you`".
- **Column masking on real PII shapes** — `national_id`, `email`, `phone` are exactly the kind of fields a real Dynamic-Data-Masking or Unity-Catalog-mask policy exists to protect, without using any actual person's data.
- **A join-heavy Gold layer** — `DIM_CUSTOMER` needs `branches` and `advisors` joined in; `FCT_COMMERCIAL_NOTES` needs `advisors` joined in — enough to make the YAML `sources` / `sql` pattern non-trivial, without needing 200 tables to make the point.
- **A naming contract in Gold** — the synthetic Postgres source uses idiomatic `snake_case`, and the Gold layer renames everything to `UPPER_SNAKE_CASE`, so the Gold layer reads as a human-readable contract that is independent of the source system's naming.

## Consequences
- Anyone reviewing this repo (an interviewer, a hiring manager) can see exactly how the pattern generalizes. Nothing sensitive was ever in the repository to begin with.
- The domain is deliberately small (5 tables, 4 Gold specs) rather than exhaustive. Depth over breadth: four well-designed, security-annotated Gold specs demonstrate the pattern as convincingly as forty would, at a fraction of the build and review cost.

# ADR 0004 — A synthetic wealth-management CRM domain ("Meridian Wealth")

## Status
Accepted.

## Context
This project reproduces the *architecture* of a real production banking CDC pipeline the author operates professionally. None of that system's data, schema, table names, hostnames, or configuration can appear here — it's proprietary, confidential, and in a regulated (banking) context. At the same time, a domain that's too simple (e.g. a generic "orders and products" e-commerce toy dataset) wouldn't exercise the parts of the architecture that actually make the real system interesting: row-level security keyed on a relationship (not just "user owns row"), column masking on PII, and a join-heavy Gold layer.

## Decision
Invent **"Meridian Wealth"**, a fictional wealth-management bank, with a small CRM-shaped schema: `branches`, `advisors`, `customers` (with PII: `national_id`, `email`, `phone`), `accounts`, `commercial_notes` (advisor interaction log), and an `advisor_customer_access` grant table. All rows are generated with [Faker](https://faker.readthedocs.io/) (seeded, so runs are reproducible) — nothing here identifies a real person, bank, or institution.

## Rationale
This shape is the minimum needed to exercise every interesting part of the real architecture honestly:
- **Row-level security keyed on a relationship, not row ownership** — an advisor sees a customer's data because `advisor_customer_access` grants it (including a "covering advisor" case, ~15% of customers), which is a materially harder and more realistic RLS rule than "you see rows where `user_id = you`".
- **Column masking on real PII shapes** — `national_id`, `email`, `phone` are exactly the kind of fields a real Dynamic-Data-Masking or Unity-Catalog-mask policy exists to protect, without using any actual person's data.
- **A join-heavy Gold layer** — `DIM_CUSTOMER` needs `branches` and `advisors` joined in; `FCT_COMMERCIAL_NOTES` needs `advisors` joined in — enough to make the YAML `parent_tables` / `definition` pattern non-trivial, without needing 200 tables to make the point.
- **Column-naming convention preserved, casing relaxed** — the real source system's columns are camelCase (matching its origin system's convention) and get renamed to `UPPER_SNAKE_CASE` in the business layer. This project's synthetic Postgres source uses idiomatic `snake_case` instead of literal camelCase (there's no reason to fight Postgres conventions to mimic a detail that isn't the interesting part), but the Gold layer still renames everything to `UPPER_SNAKE_CASE` — preserving the lesson ("the business layer is a human-readable contract, independent of the source system's naming") without preserving an arbitrary cosmetic detail.

## Consequences
- Anyone reviewing this repo (an interviewer, a hiring manager) can see exactly how the pattern generalizes without needing any knowledge of the real system it's inspired by, and without the author needing to redact anything after the fact — nothing sensitive was ever in the repository to begin with.
- The domain is deliberately small (5 tables, 4 Gold specs) rather than exhaustive. Depth over breadth: four well-designed, security-annotated Gold specs demonstrate the pattern as convincingly as forty would, at a fraction of the build and review cost.

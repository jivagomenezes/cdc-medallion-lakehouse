# Airflow DAG (planned)

Not yet implemented. Scope: a local Airflow instance (via `docker-compose`, real Airflow — not simulated) orchestrating `bronze_ingest` → `silver_build` → `gold_build`, as a typical daily DAG (wait for CDC → Silver → Gold, with run-log-based dependency checks between steps). Optional for the local track; can be built any time after Milestone 1.

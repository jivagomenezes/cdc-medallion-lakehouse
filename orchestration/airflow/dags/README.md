# Airflow DAG (planned)

Not yet implemented. Scope: a local Airflow instance (via `docker-compose`, real Airflow — not simulated) orchestrating `ingestion_start` → `archive_start` → `compute_start`, mirroring the production pipeline's daily DAG (wait for CDC → archive → compute, with context-log-based dependency checks between steps). Optional for the local track; can be built any time after Milestone 1.

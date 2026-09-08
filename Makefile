DATE ?= $(shell date +%Y-%m-%d)

.PHONY: up down logs seed mutate validate ingest archive compute pipeline test generate-security psql lint

up:
	docker compose up -d
	@echo "Waiting for Kafka Connect..."
	./scripts/wait_for.sh http://localhost:8083/connectors 90
	./scripts/register_connector.sh

down:
	docker compose down -v

logs:
	docker compose logs -f

seed:
	uv run python -m seed.generate seed --customers 200

mutate:
	uv run python -m seed.generate mutate --ops 30

validate:
	uv run python -m engine.validator specs/business

ingest:
	uv run python -m jobs.ingestion_start

archive:
	uv run python -m jobs.archive_start --business-date $(DATE)

compute:
	uv run python -m jobs.compute_start --business-date $(DATE)

pipeline: ingest
	$(MAKE) archive DATE=$(DATE)
	$(MAKE) compute DATE=$(DATE)

generate-security:
	uv run python -m security.generate_policies

test:
	uv run pytest -q

psql:
	docker compose exec postgres psql -U meridian -d meridian

DATE ?= $(shell date +%Y-%m-%d)

.PHONY: up down logs seed mutate validate bronze silver gold pipeline test generate-security psql lint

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
	uv run python -m engine.validator specs/gold

bronze:
	uv run python -m jobs.bronze_ingest

silver:
	uv run python -m jobs.silver_build --business-date $(DATE)

gold:
	uv run python -m jobs.gold_build --business-date $(DATE)

pipeline: bronze
	$(MAKE) silver DATE=$(DATE)
	$(MAKE) gold DATE=$(DATE)

generate-security:
	uv run python -m security.generate_policies

test:
	uv run pytest -q

psql:
	docker compose exec postgres psql -U meridian -d meridian

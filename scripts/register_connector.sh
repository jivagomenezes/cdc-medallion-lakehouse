#!/usr/bin/env bash
# Registers the Debezium PostgreSQL connector against the local Kafka Connect
# REST API. Safe to re-run: PUT on /connectors/<name>/config is idempotent.
set -euo pipefail

CONNECT_URL="${CONNECT_URL:-http://localhost:8083}"
CONNECTOR_NAME="meridian-postgres-connector"

curl -s -X PUT "${CONNECT_URL}/connectors/${CONNECTOR_NAME}/config" \
  -H "Content-Type: application/json" \
  -d @- <<'EOF'
{
  "connector.class": "io.debezium.connector.postgresql.PostgresConnector",
  "database.hostname": "postgres",
  "database.port": "5432",
  "database.user": "meridian",
  "database.password": "meridian",
  "database.dbname": "meridian",
  "topic.prefix": "meridian",
  "slot.name": "meridian_slot",
  "publication.name": "dbz_publication",
  "plugin.name": "pgoutput",
  "table.include.list": "public.branches,public.advisors,public.customers,public.accounts,public.commercial_notes,public.advisor_customer_access",
  "key.converter": "org.apache.kafka.connect.json.JsonConverter",
  "key.converter.schemas.enable": "false",
  "value.converter": "org.apache.kafka.connect.json.JsonConverter",
  "value.converter.schemas.enable": "false",
  "tombstones.on.delete": "false",
  "snapshot.mode": "initial"
}
EOF
echo
echo "Registered ${CONNECTOR_NAME}. Check status with:"
echo "  curl -s ${CONNECT_URL}/connectors/${CONNECTOR_NAME}/status"

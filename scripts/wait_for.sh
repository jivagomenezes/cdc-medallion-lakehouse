#!/usr/bin/env bash
# Polls a URL until it responds at all (any HTTP status means "the server is up"),
# or exits non-zero after a timeout. Used to gate connector registration on
# Kafka Connect actually being ready to accept REST calls.
set -euo pipefail

URL="${1:?usage: wait_for.sh <url> [timeout_seconds]}"
TIMEOUT="${2:-60}"
elapsed=0

while true; do
  code=$(curl -s -o /dev/null -w "%{http_code}" "$URL" 2>/dev/null || echo "000")
  if [[ "$code" != "000" ]]; then
    echo "$URL is up (HTTP $code)."
    exit 0
  fi
  elapsed=$((elapsed + 2))
  if [[ "$elapsed" -ge "$TIMEOUT" ]]; then
    echo "Timed out waiting for $URL after ${TIMEOUT}s" >&2
    exit 1
  fi
  sleep 2
done

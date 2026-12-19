#!/usr/bin/env bash
set -u
cd "$(dirname "$0")/.."
mkdir -p logs
exec 9>logs/daily.lock
if ! flock -n 9; then
  echo "$(date -Is) another run is active, exiting" >> logs/daily.log
  exit 0
fi
if [ "${FORCE:-0}" != 1 ] && [ -n "$(find logs/last_ok -mmin -360 2>/dev/null)" ]; then
  echo "$(date -Is) a successful run finished under 6 hours ago, skipping" >> logs/daily.log
  exit 0
fi
{
  echo "=== $(date -Is) start"
  source .venv/bin/activate
  for i in $(seq 1 18); do docker info >/dev/null 2>&1 && break; sleep 10; done
  if ! docker info >/dev/null 2>&1; then
    echo "docker is not available after 3 minutes; start Docker Desktop"
    exit 2
  fi
  docker compose up -d postgres minio
  for i in $(seq 1 30); do
    [ "$(docker inspect -f '{{.State.Health.Status}}' mandi_postgres 2>/dev/null)" = healthy ] && break
    sleep 5
  done
  python -m pipeline.daily
  code=$?
  [ "$code" -eq 0 ] && touch logs/last_ok
  echo "=== $(date -Is) end exit=$code"
  exit $code
} >> logs/daily.log 2>&1

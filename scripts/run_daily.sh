#!/usr/bin/env bash
set -u
cd "$(dirname "$0")/.."
mkdir -p logs
exec 9>logs/daily.lock
if ! flock -n 9; then
  echo "$(date -Is) another run is active, exiting" >> logs/daily.log
  exit 0
fi
{
  echo "=== $(date -Is) start"
  source .venv/bin/activate
  if ! docker info >/dev/null 2>&1; then
    echo "docker is not available; start Docker Desktop and re-run"
    exit 2
  fi
  docker compose up -d postgres minio
  for i in $(seq 1 30); do
    [ "$(docker inspect -f '{{.State.Health.Status}}' mandi_postgres 2>/dev/null)" = healthy ] && break
    sleep 5
  done
  python -m pipeline.daily
  code=$?
  echo "=== $(date -Is) end exit=$code"
  exit $code
} >> logs/daily.log 2>&1

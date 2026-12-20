#!/usr/bin/env bash
# One-time setup on an empty stack: applies all migrations in order, creates the read-only role and the object-store buckets.
set -euo pipefail
cd "$(dirname "$0")/.."
set -a; . ./.env; set +a
: "${METABASE_RO_PASSWORD:?set METABASE_RO_PASSWORD (8+ characters) in .env or the environment}"
PSQL=(docker compose exec -T postgres psql -v ON_ERROR_STOP=1 -v "ro_password=$METABASE_RO_PASSWORD" -U "$POSTGRES_USER" -d "$POSTGRES_DB")
for f in infra/postgres/migrations/*.sql; do
  echo "applying $f"
  "${PSQL[@]}" < "$f" > /dev/null
done
python - <<'PY'
from ingestion.storage import BUCKET, s3_client

s3, want = s3_client(), ("raw", "curated")
have = {b["Name"] for b in s3.list_buckets()["Buckets"]}
for b in want:
    if b not in have:
        s3.create_bucket(Bucket=b)
        print("created bucket", b)
print("buckets ready:", ", ".join(want))
PY
echo "setup done"

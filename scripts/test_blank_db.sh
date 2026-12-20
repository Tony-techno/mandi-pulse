#!/usr/bin/env bash
# Applies the init script and every migration, twice, to a throwaway Postgres and checks the result.
# Publishes no ports and removes its container on exit. Touches nothing else.
cd "$(dirname "$0")/.."
set -a; . ./.env; set +a
NAME=mandi_blank_test
docker rm -f $NAME >/dev/null 2>&1
if ! docker run -d --name $NAME -e POSTGRES_USER="$POSTGRES_USER" -e POSTGRES_PASSWORD=testpw_only -e POSTGRES_DB="$POSTGRES_DB" \
     -v "$PWD/infra/postgres/init:/docker-entrypoint-initdb.d:ro" --memory 400m postgres:16-alpine >/dev/null; then
  echo "could not start the test container; no migration was tested"; exit 2
fi
trap 'docker rm -f $NAME >/dev/null 2>&1' EXIT
ready=0
for i in $(seq 1 40); do
  [ "$(docker logs $NAME 2>&1 | grep -c 'ready to accept connections')" -ge 2 ] && { ready=1; break; }
  sleep 2
done
[ $ready -eq 1 ] || { echo "the test database never finished starting"; docker logs $NAME 2>&1 | tail -n 8; exit 2; }
run() { docker exec -i $NAME psql -v ON_ERROR_STOP=1 -v ro_password=testro_only -U "$POSTGRES_USER" -d "$POSTGRES_DB" "$@" < /dev/null; }
fail=0
for pass in 1 2; do
  for f in infra/postgres/migrations/*.sql; do
    if docker exec -i $NAME psql -v ON_ERROR_STOP=1 -v ro_password=testro_only -U "$POSTGRES_USER" -d "$POSTGRES_DB" < "$f" > /tmp/mig.out 2>&1; then
      [ $pass -eq 1 ] && echo "ok       $f"
    else
      echo "FAILED (pass $pass) $f"; tail -n 3 /tmp/mig.out; fail=1
    fi
  done
  [ $pass -eq 1 ] && echo "--- first pass done; applying everything a second time ---"
done
echo "--- result ---"
run -Atc "select 'schemas: ' || string_agg(schema_name, ',' order by schema_name) from information_schema.schemata where schema_name in ('raw','staging','marts','ops')"
run -Atc "select 'ops tables: ' || string_agg(table_name, ',' order by table_name) from information_schema.tables where table_schema = 'ops'"
run -Atc "select 'raw tables: ' || string_agg(table_name, ',' order by table_name) from information_schema.tables where table_schema = 'raw'"
run -Atc "select 'metabase_ro exists: ' || exists(select 1 from pg_roles where rolname = 'metabase_ro')"
run -Atc "select 'timeouts for the pipeline role: ' || array_to_string(setconfig, ', ') from pg_db_role_setting s join pg_roles r on r.oid = s.setrole where r.rolname = '$POSTGRES_USER'"
[ $fail -eq 0 ] && echo "BLANK-DATABASE TEST PASSED" || echo "BLANK-DATABASE TEST FAILED"
exit $fail

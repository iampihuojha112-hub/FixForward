#!/bin/bash
# FULL-CHAIN test: Postgres 16 + pgvector (stand-in for Supabase auth/storage) -> REAL PostgREST -> REAL FastAPI backend.
# NOT Supabase: Supabase Auth (GoTrue), the Storage API and the Kong gateway are NOT exercised.
# Needs the PostgREST binary at $PGRST (default /tmp/pgrst/postgrest; download from github.com/PostgREST/postgrest/releases).
set -e
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"; PGRST="${PGRST:-/tmp/pgrst/postgrest}"; SECRET="live-test-secret-live-test-secret-1234"
PY="${PY:-python}"
pkill -x postgrest 2>/dev/null || true; pkill -f "[l]ive_stack_proxy" 2>/dev/null || true; sleep 1
bash "$ROOT/database/tests/run_db_tests.sh" > /tmp/db.log 2>&1 || { tail -20 /tmp/db.log; exit 1; }
su postgres -c "psql -p 5433 -q -d fftest -c \"do \\\$\\\$ begin if not exists (select 1 from pg_roles where rolname='authenticator') then create role authenticator noinherit login password 'pw'; end if; end \\\$\\\$; grant anon, authenticated, service_role to authenticator;\"" 2>/dev/null
cat > /tmp/pgrst.conf <<CONF
db-uri = "postgres://authenticator:pw@127.0.0.1:5433/fftest"
db-schemas = "public"
db-anon-role = "anon"
jwt-secret = "$SECRET"
server-host = "127.0.0.1"
server-port = 3001
CONF
(setsid nohup "$PGRST" /tmp/pgrst.conf > /tmp/pgrst.log 2>&1 < /dev/null &)
(setsid nohup python3 "$ROOT/database/tests/live_stack_proxy.py" http://127.0.0.1:3001 3002 > /tmp/proxy.log 2>&1 < /dev/null &)
for i in $(seq 1 30); do curl -s -o /dev/null http://127.0.0.1:3002/rest/v1/ && break; sleep 1; done
curl -s -o /dev/null -w "gateway status: %{http_code}\n" http://127.0.0.1:3002/rest/v1/
cd "$ROOT/backend"
set +e
LIVE_STACK=1 LIVE_SECRET="$SECRET" LIVE_REST="http://127.0.0.1:3002" timeout 200 $PY -m pytest tests/integration -q --tb=short -p no:cacheprovider "$@"
rc=$?; pkill -x postgrest 2>/dev/null || true; pkill -f "[l]ive_stack_proxy" 2>/dev/null || true; exit $rc

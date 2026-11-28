#!/bin/bash
# Runs all migrations + tests on a throw-away local Postgres 16 with pgvector. Needs: postgresql, postgresql-16-pgvector.
# Usage (Linux/WSL/CI):  bash database/tests/run_db_tests.sh
set -e
ROOT="$(cd "$(dirname "$0")/../.." && pwd)"; PGBIN=/usr/lib/postgresql/16/bin
pg_createcluster 16 main --start
pg_ctlcluster 16 main start
sleep 3
su postgres -c "psql -p 5433 -q -c 'drop database if exists fftest'" ; su postgres -c "psql -p 5433 -q -c 'create database fftest'"
P="su postgres -c"
run() { su postgres -c "psql -p 5433 -v ON_ERROR_STOP=1 -q -d fftest -f -" < "$1"; }
run "$ROOT/database/tests/supabase_stub.sql"
for f in "$ROOT"/database/migrations/*.sql; do echo "migration: $(basename $f)"; run "$f"; done
for f in "$ROOT"/database/tests/test_*.sql; do echo "test: $(basename $f)"; run "$f"; done
echo "ALL DATABASE CHECKS PASSED"

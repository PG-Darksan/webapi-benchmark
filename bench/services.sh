#!/usr/bin/env bash
# 測定専用の PostgreSQL (5433) と Redis (6380) を CPU1 に固定して起動・停止する。既存の DB には触らない
set -euo pipefail
cd "$(dirname "$0")"
RUN="${BENCH_RUN_DIR:-/tmp/webapi-bench}"; PGBIN="$(ls -d /usr/lib/postgresql/*/bin | sort -V | tail -1)"; DATA="$RUN/pg"
case "${1:-start}" in
  start)
    mkdir -p "$RUN"; chmod 755 "$RUN"
    if [ ! -d "$DATA" ]; then
      install -d -o postgres -g postgres -m 700 "$DATA"
      su postgres -c "$PGBIN/initdb -D $DATA -A trust --locale=C.UTF-8 -E UTF8" >/dev/null
      cat >> "$DATA/postgresql.conf" <<C
port = 5433
listen_addresses = '127.0.0.1'
unix_socket_directories = '$DATA'
max_connections = 200
shared_buffers = 256MB
C
    fi
    su postgres -c "taskset -c 1 $PGBIN/pg_ctl -D $DATA -w -l $DATA/server.log start" >/dev/null
    taskset -c 1 redis-server --port 6380 --bind 127.0.0.1 --save '' --appendonly no --daemonize yes --pidfile "$RUN/redis.pid" --dir "$RUN" >/dev/null
    export PGHOST=127.0.0.1 PGPORT=5433
    psql -qU postgres -tc "SELECT 1 FROM pg_roles WHERE rolname='bench'" postgres | grep -q 1 ||
      psql -qU postgres postgres -c "CREATE ROLE bench LOGIN PASSWORD 'bench'" -c "CREATE DATABASE bench OWNER bench"
    psql -qU bench bench -v ON_ERROR_STOP=1 -f seed.sql 2>&1 | grep -v NOTICE || true
    psql -U bench bench -Atc "SELECT format('SET item:%s ''%s''', id, json_build_object('id',id,'name',name,'price',price,'stock',stock,'description',description)::jsonb) FROM items" |
      redis-cli -p 6380 | sort | uniq -c
    ;;
  stop)
    su postgres -c "$PGBIN/pg_ctl -D $DATA -m fast stop" || true
    redis-cli -p 6380 shutdown nosave || true
    ;;
esac

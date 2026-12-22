#!/usr/bin/env bash
# 全測定を順番に実行する (約80分)。測定どうしが干渉するため並列化しないこと。再実行すると続きから再開する
set -euo pipefail
cd "$(dirname "$0")"
unset JAVA_TOOL_OPTIONS _JAVA_OPTIONS
ulimit -n 20000
run() { taskset -c 2,3 python3 run.py "$@"; }
python3 env_info.py > /dev/null
run --phase startup || run --phase startup
run --phase throughput || run --phase throughput
run --phase latency || run --phase latency
run --phase coldstart --only node-express ruby-rails go-gin dart-shelf
run --phase coldstart --only java-spring java-httpserver --windows 30

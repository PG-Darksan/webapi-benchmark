#!/usr/bin/env bash
# あとから実装を追加して測る。使い方: bench/add.sh <名前> <実装キー...>   例: bench/add.sh dart dart-http dart-shelf
# マシンの速さは時間とともに変わるので、測定済みの3種も基準として一緒に測り、前回とのずれを summarize.py で確かめる
set -euo pipefail
cd "$(dirname "$0")"
unset JAVA_TOOL_OPTIONS _JAVA_OPTIONS
ulimit -n 20000
NAME="$1"; shift
CONTROLS=(go-nethttp ruby-rack node-express)
OUT="../results/raw/added"
run() { taskset -c 2,3 python3 run.py "$@"; }
python3 env_info.py > /dev/null
for phase in startup throughput latency; do
  run --phase $phase --only "$@" "${CONTROLS[@]}" --out "$OUT/$NAME-$phase.jsonl" ||
    run --phase $phase --only "$@" "${CONTROLS[@]}" --out "$OUT/$NAME-$phase.jsonl"
done
run --phase coldstart --only "$@" --out "$OUT/$NAME-coldstart.jsonl"

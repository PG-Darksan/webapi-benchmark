#!/usr/bin/env bash
# 全実装の依存を入れてビルドする (Ubuntu 24.04)。
# 前提: Node.js 22, Bun, Python 3.13, Go, Rust, Dart, JDK 21 + Maven, PHP 8.3 + Composer, Ruby 3.3, PostgreSQL 16, Redis
set -euo pipefail
cd "$(dirname "$0")/.."
if [ -d /opt/ruby-yjit/bin ]; then export PATH="/opt/ruby-yjit/bin:$PATH"; fi

for c in wrk nginx php-fpm8.3 vegeta node bun python3 go cargo dart mvn composer bundle redis-server psql; do
  command -v "$c" > /dev/null || { echo "$c がありません。docs/04_再現手順.md を見てください" >&2; exit 1; }
done

python3 bench/gen_items.py
(cd servers/node && npm ci --no-audit --no-fund)
(cd servers/bun && bun install --frozen-lockfile)
for d in python-fastapi python-flask; do
  (cd "servers/$d" && { [ -d .venv ] || python3 -m venv .venv; } && .venv/bin/pip install -q -r requirements.txt)
done
(cd servers/go && go build -o bin/ ./cmd/...)
(cd servers/rust && cargo build --release --locked)
(cd servers/dart && dart pub get --enforce-lockfile && mkdir -p build && for b in http shelf; do dart compile exe "bin/$b.dart" -o "build/$b"; done)
for d in java-httpserver java-spring; do (cd "servers/$d" && mvn -q -B package); done
for d in ruby-rack ruby-rails; do (cd "servers/$d" && bundle config set --local path vendor/bundle && bundle install --quiet); done
servers/php-laravel/build.sh
echo "準備ができました。bench/services.sh start → bench/verify.py → bench/all.sh の順に実行してください"

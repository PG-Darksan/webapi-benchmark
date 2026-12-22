#!/usr/bin/env bash
# 依存の導入と本番用キャッシュ (設定・ルート・イベント) の生成
set -euo pipefail
cd "$(dirname "$0")"
export COMPOSER_ALLOW_SUPERUSER=1
cp env.bench .env
[ -d vendor/laravel/framework ] || composer install --no-dev --no-interaction --no-scripts --optimize-autoloader
composer dump-autoload --no-dev --no-scripts --optimize --quiet
php artisan package:discover --quiet
php artisan config:cache && php artisan route:cache && php artisan event:cache
chmod -R a+rwX storage bootstrap/cache

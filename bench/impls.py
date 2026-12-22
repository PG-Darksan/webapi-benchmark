"""比較対象の一覧と起動方法"""
import os, pathlib

ROOT = pathlib.Path(__file__).resolve().parent.parent
SERVERS = ROOT / "servers"
RUN = pathlib.Path(os.environ.get("BENCH_RUN_DIR", "/tmp/webapi-bench"))
PORT, PG_PORT, REDIS_PORT = 8080, 5433, 6380

ENV = {
    "PATH": os.environ["PATH"], "HOME": os.environ.get("HOME", "/root"), "LANG": "C.UTF-8",
    "PORT": str(PORT), "SHARED_DIR": str(SERVERS / "shared"),
    "DATABASE_URL": f"postgres://bench:bench@127.0.0.1:{PG_PORT}/bench",
    "PGHOST": "127.0.0.1", "PGPORT": str(PG_PORT), "PGDATABASE": "bench", "PGUSER": "bench", "PGPASSWORD": "bench",
    "PDO_DSN": f"pgsql:host=127.0.0.1;port={PG_PORT};dbname=bench",
    "REDIS_URL": f"redis://127.0.0.1:{REDIS_PORT}", "REDIS_PORT": str(REDIS_PORT),
    "NODE_ENV": "production", "RAILS_ENV": "production", "RACK_ENV": "production",
    "RUBY_YJIT_ENABLE": "1",  # Rails は既定で YJIT を有効にするので、Rack 側も条件をそろえる
}
JAVA = ["java", "-Xmx512m"]


def _php(root):
    def prepare():
        for name in ("php-fpm.conf", "nginx.conf"):
            t = (SERVERS / "php-common" / name).read_text()
            for k, v in {"__RUN__": RUN, "__PORT__": PORT, "__ROOT__": root}.items():
                t = t.replace(k, str(v))
            (RUN / name).write_text(t)
        (RUN / "php.sock").unlink(missing_ok=True)
    return dict(cwd=root, prepare=prepare,
                cmds=[["php-fpm8.3", "-F", "-O", "-R", "-d", "opcache.enable=1", "-d", "opcache.validate_timestamps=0", "-y", str(RUN / "php-fpm.conf")], ["nginx", "-c", str(RUN / "nginx.conf")]])


def _one(cwd, *cmd, **env):
    return dict(cwd=SERVERS / cwd, cmds=[list(cmd)], env=env)


# YJIT 付きでビルドした Ruby があればそれを使う (docs/04 参照)
_RUBY_BIN = pathlib.Path(os.environ.get("BENCH_RUBY_BIN", "/opt/ruby-yjit/bin"))
if _RUBY_BIN.exists():
    ENV["PATH"] = f"{_RUBY_BIN}:{ENV['PATH']}"
_BUNDLE = ["bundle", "exec", "puma", "-C", "puma.rb"]
_G = str(SERVERS / "go/bin") + "/"
_D = str(SERVERS / "dart/build") + "/"
_R = str(SERVERS / "rust/target/release") + "/"

# key: (言語, 表示名, 種別, 起動方法)   種別 raw=標準機能のみ・薄い層 / fw=フレームワーク
IMPLS = {
    "rust-axum": ("Rust", "Rust / axum", "fw", _one("rust", _R + "axum")),
    "rust-actix": ("Rust", "Rust / Actix Web", "fw", _one("rust", _R + "actix")),
    "dart-http": ("Dart", "Dart / dart:io", "raw", _one("dart", _D + "http")),
    "dart-shelf": ("Dart", "Dart / Shelf", "fw", _one("dart", _D + "shelf")),
    "go-nethttp": ("Go", "Go / net/http", "raw", _one("go", _G + "nethttp")),
    "go-gin": ("Go", "Go / Gin", "fw", _one("go", _G + "gin")),
    "java-httpserver": ("Java", "Java / JDK HttpServer", "raw", _one("java-httpserver", *JAVA, "-Dsun.net.httpserver.nodelay=true", "-jar", "target/app.jar")),
    "java-spring": ("Java", "Java / Spring Boot", "fw", _one("java-spring", *JAVA, "-jar", "target/app.jar")),
    "bun-serve": ("Bun", "Bun / Bun.serve", "raw", _one("bun", "bun", "serve.ts")),
    "bun-hono": ("Bun", "Bun / Hono", "fw", _one("bun", "bun", "hono.ts")),
    "node-http": ("Node.js", "Node.js / node:http", "raw", _one("node", "node", "http.js")),
    "node-fastify": ("Node.js", "Node.js / Fastify", "fw", _one("node", "node", "fastify.js")),
    "node-express": ("Node.js", "Node.js / Express", "fw", _one("node", "node", "express.js")),
    "python-fastapi": ("Python", "Python / FastAPI", "fw", _one("python-fastapi", ".venv/bin/uvicorn", "app:app", "--host", "127.0.0.1", "--port", str(PORT), "--no-access-log", "--log-level", "warning", "--backlog", "1024")),
    "python-flask": ("Python", "Python / Flask", "fw", _one("python-flask", ".venv/bin/gunicorn", "app:app", "-b", f"127.0.0.1:{PORT}", "-w", "3", "-k", "gthread", "--threads", "4", "--log-level", "warning", "--backlog", "1024")),
    "php-plain": ("PHP", "PHP / 素のPHP", "raw", _php(SERVERS / "php-plain/public")),
    "php-laravel": ("PHP", "PHP / Laravel", "fw", _php(SERVERS / "php-laravel/public")),
    "ruby-rack": ("Ruby", "Ruby / Rack + Puma", "raw", _one("ruby-rack", *_BUNDLE)),
    "ruby-rails": ("Ruby", "Ruby / Rails (API)", "fw", _one("ruby-rails", *_BUNDLE)),
}

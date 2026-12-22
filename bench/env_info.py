#!/usr/bin/env python3
"""測定環境とバージョンを results/environment.json に記録する"""
import json, os, pathlib, platform, re, subprocess
from impls import ENV, ROOT, SERVERS

E = {k: v for k, v in os.environ.items() if k not in ("JAVA_TOOL_OPTIONS", "_JAVA_OPTIONS")} | {"PATH": ENV["PATH"], "RUBY_YJIT_ENABLE": "1"}


def sh(c):
    r = subprocess.run(c, shell=True, capture_output=True, text=True, env=E, cwd=SERVERS)
    return (r.stdout + r.stderr).strip().splitlines()[0] if (r.stdout + r.stderr).strip() else ""


def grep(path, pat):
    m = re.search(pat, (SERVERS / path).read_text(), re.S)
    return m.group(1) if m else ""


def lock(crate):
    return grep("rust/Cargo.lock", rf'name = "{crate}"\nversion = "([^"]+)"')


mem = re.search(r"MemTotal:\s+(\d+)", open("/proc/meminfo").read()).group(1)
node = lambda p: json.loads((SERVERS / f"node/node_modules/{p}/package.json").read_text())["version"]
info = {
    "machine": {"cpu": re.search(r"model name\s*: (.+)", open("/proc/cpuinfo").read()).group(1), "vcpus": os.cpu_count(),
                "memory_gb": round(int(mem) / 1048576, 1), "os": re.search(r'PRETTY_NAME="(.+)"', open("/etc/os-release").read()).group(1),
                "kernel": platform.release(), "virtualization": "KVM (クラウド上の仮想マシン)"},
    "runtimes": {"Node.js": sh("node --version"), "Bun": sh("bun --version"), "Python": sh("python3 --version"), "Go": sh("go version"),
                 "Rust": sh("rustc --version"), "Dart": sh("dart --version"), "Java": sh("java -version"), "PHP": sh("php-fpm8.3 --version"), "Ruby": sh("ruby --version")},
    "frameworks": {"axum": lock("axum"), "Actix Web": lock("actix-web"), "Gin": grep("go/go.mod", r"gin-gonic/gin (\S+)"),
                   "Spring Boot": grep("java-spring/pom.xml", r"starter-parent</artifactId><version>([^<]+)"),
                   "Shelf": grep("dart/pubspec.lock", r'\n  shelf:.*?version: "([^"]+)"'),
                   "Hono": grep("bun/package.json", r'"hono": "([^"]+)"'), "Fastify": node("fastify"), "Express": node("express"),
                   "FastAPI": grep("python-fastapi/requirements.txt", r"fastapi==(\S+)"), "Uvicorn": grep("python-fastapi/requirements.txt", r"uvicorn==(\S+)"),
                   "Flask": grep("python-flask/requirements.txt", r"flask==(\S+)"), "Gunicorn": grep("python-flask/requirements.txt", r"gunicorn==(\S+)"),
                   "Laravel": sh("php php-laravel/artisan --version"), "Puma": grep("ruby-rack/Gemfile", r'"puma", "([^"]+)"'),
                   "Rails": grep("ruby-rails/Gemfile", r'"rails", "([^"]+)"')},
    "services": {"PostgreSQL": sh("psql --version"), "Redis": sh("redis-server --version"), "nginx": sh("nginx -v")},
    "load_tools": {"wrk": sh("wrk -v"), "vegeta": sh("go version -m $(which vegeta) | grep -P '\\tmod\\t' | awk '{print $3}'")},
}
out = ROOT / "results/environment.json"
out.write_text(json.dumps(info, ensure_ascii=False, indent=2) + "\n")
print(out.read_text())

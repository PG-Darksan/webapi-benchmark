#!/usr/bin/env python3
"""ベンチマーク本体。結果を results/raw/*.jsonl に1測定1行で追記する。

  run.py --phase throughput  [--rounds 3]   最大スループット (wrk, 64接続)
  run.py --phase latency     [--rounds 3]   一定負荷 (毎秒100件) でのレイテンシ (vegeta, /db)
  run.py --phase startup     [--rounds 5]   起動時間と起動直後のメモリ
  run.py --phase coldstart                  起動直後からのスループットの推移 (/json)

途中で止まっても、同じコマンドで続きから再開する。
"""
import argparse, json, os, pathlib, random, resource, subprocess, sys, time
from impls import IMPLS, PORT, ROOT, RUN
from lib import LOAD_CPUS, Server, core_times, core_usage, cpu_seconds, pss_mb

LUA = ROOT / "bench/lua"
BASE = f"http://127.0.0.1:{PORT}"
ENDPOINTS = {
    "json": ("/json", "get.lua"), "items": ("/items", "get.lua"), "orders": ("/orders", "post.lua"),
    "db": ("/db/", "random_id.lua"), "cache": ("/cache/", "random_id.lua"),
}


def wrk(ep, seconds, conns):
    path, lua = ENDPOINTS[ep]
    out = subprocess.run(["taskset", "-c", LOAD_CPUS, "wrk", "-t2", f"-c{conns}", f"-d{seconds}s", "--timeout", "10s", "-s", str(LUA / lua), BASE + path],
                         env={**os.environ, "LUA_DIR": str(LUA)}, capture_output=True, text=True, check=True).stdout
    return json.loads(next(l for l in out.splitlines() if l.startswith("RESULT "))[7:])


def warmup_seconds(key, a):
    """JVM は JIT が落ち着くまで長くかかるため、他より長く慣らす (docs/01 参照)"""
    return a.jvm_warmup if key.startswith("java-") else a.warmup


def throughput(s, a):
    rows = []
    for ep in ENDPOINTS:
        wrk(ep, warmup_seconds(s.key, a), a.conns)
        c0, l0, k0 = cpu_seconds(s.pids), resource.getrusage(resource.RUSAGE_CHILDREN), core_times()
        r = wrk(ep, a.seconds, a.conns)
        k1, l1, c1 = core_times(), resource.getrusage(resource.RUSAGE_CHILDREN), cpu_seconds(s.pids)
        busy, steal = core_usage(k0, k1)
        u, y = c1[0] - c0[0], c1[1] - c0[1]
        rows.append({"endpoint": ep, **r, "server_cpu_us_per_req": round((u + y) / max(1, r["requests"]) * 1e6, 2),
                     "server_cpu_user_s": round(u, 2), "server_cpu_sys_s": round(y, 2),
                     "loadgen_cpu_s": round(l1.ru_utime + l1.ru_stime - l0.ru_utime - l0.ru_stime, 2),
                     "core_busy": busy, "steal": steal, "pss_mb": round(pss_mb(s.pids), 1)})
    return rows


def latency(s, a):
    rnd = random.Random(1)
    targets = RUN / "targets.txt"
    targets.write_text("".join(f"GET {BASE}/db/{rnd.randint(1, 10000)}\n" for _ in range(5000)))
    wrk("db", warmup_seconds(s.key, a), a.conns)
    time.sleep(1)
    k0, c0 = core_times(), cpu_seconds(s.pids)
    p = subprocess.run(f"taskset -c {LOAD_CPUS} vegeta attack -rate={a.rate} -duration={a.seconds}s -connections=64 -max-workers=512 -targets={targets} | vegeta report -type=json",
                       shell=True, capture_output=True, text=True, check=True, env={**os.environ, "GOMAXPROCS": "2"})
    k1, c1 = core_times(), cpu_seconds(s.pids)
    r = json.loads(p.stdout)
    busy, steal = core_usage(k0, k1)
    lat = {k + "_ms": round(v / 1e6, 4) for k, v in r["latencies"].items() if k != "total"}
    return [{"endpoint": "db", "rate": a.rate, "requests": r["requests"], "success": r["success"], **lat,
             "server_cpu_util": round((sum(c1) - sum(c0)) / a.seconds, 4), "core_busy": busy, "steal": steal}]


def startup(s, a):
    time.sleep(0.5)
    return [{"startup_ms": round(s.startup_s * 1000, 1), "idle_pss_mb": round(pss_mb(s.pids), 1)}]


def coldstart(s, a):
    return [{"endpoint": "json", "window": n, "window_s": a.seconds, "rps": wrk("json", a.seconds, a.conns)["rps"]} for n in range(1, 16)]


DEFAULTS = {"throughput": dict(rounds=3, warmup=2, seconds=5), "latency": dict(rounds=3, warmup=2, seconds=10),
            "startup": dict(rounds=5, warmup=0, seconds=0), "coldstart": dict(rounds=1, warmup=0, seconds=2)}


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--phase", choices=DEFAULTS, required=True)
    for k in ("rounds", "warmup", "seconds"):
        ap.add_argument(f"--{k}", type=int)
    ap.add_argument("--conns", type=int, default=64)
    ap.add_argument("--rate", type=int, default=100)
    ap.add_argument("--jvm-warmup", type=int, default=15)
    ap.add_argument("--only", nargs="*", choices=IMPLS)
    ap.add_argument("--out", type=pathlib.Path)
    a = ap.parse_args()
    for k, v in DEFAULTS[a.phase].items():
        if getattr(a, k) is None:
            setattr(a, k, v)
    out = a.out or ROOT / "results/raw" / f"{a.phase}.jsonl"
    out.parent.mkdir(parents=True, exist_ok=True)
    done = {(r["round"], r["impl"]) for r in map(json.loads, out.read_text().splitlines())} if out.exists() else set()
    for v in ("JAVA_TOOL_OPTIONS", "_JAVA_OPTIONS"):
        os.environ.pop(v, None)
    for rnd in range(1, a.rounds + 1):
        order = list(a.only or IMPLS)
        random.Random(1000 + rnd).shuffle(order)  # 時間帯による揺れが特定の実装に偏らないよう、毎回並べ替える
        for key in order:
            if (rnd, key) in done:
                continue
            with Server(key) as s:
                rows = globals()[a.phase](s, a)
                if a.phase == "throughput":
                    rows = [{**r, "startup_ms": round(s.startup_s * 1000, 1)} for r in rows]
            with out.open("a") as f:
                for r in rows:
                    f.write(json.dumps({"round": rnd, "impl": key, "ts": int(time.time()), **r}) + "\n")
            print(f"[{time.strftime('%H:%M:%S')}] r{rnd} {key:16s}", " ".join(
                f"{r['endpoint']}={r['rps']:.0f}" if "rps" in r else f"{r['endpoint']}:p50={r['50th_ms']:.2f} p99={r['99th_ms']:.2f}" if "endpoint" in r else str(r) for r in rows), flush=True)


if __name__ == "__main__":
    sys.exit(main())

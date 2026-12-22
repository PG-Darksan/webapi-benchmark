#!/usr/bin/env python3
"""results/raw/*.jsonl を集計して results/summary.csv, latency.csv, startup.csv, coldstart.csv を作る"""
import csv, json, statistics as st
from impls import IMPLS, ROOT

RAW, OUT = ROOT / "results/raw", ROOT / "results"
EPS = ["json", "items", "orders", "db", "cache"]


def read(f):
    return [json.loads(l) for l in f.read_text().splitlines()] if f.exists() else []


def load(phase):
    """本測定に、bench/add.sh であとから追加した実装を足す。追加分に含まれる基準の実装は、ずれの確認にだけ使う"""
    rows = read(RAW / f"{phase}.jsonl")
    known = {r["impl"] for p in ("throughput",) for r in read(RAW / f"{p}.jsonl")}
    return rows + [r for f in sorted((RAW / "added").glob(f"*-{phase}.jsonl")) for r in read(f) if r["impl"] not in known]


def controls():
    """追加の測定で一緒に測った基準の実装が、本測定と同じ速さだったかを比べる"""
    base, out = read(RAW / "throughput.jsonl"), []
    for f in sorted((RAW / "added").glob("*-throughput.jsonl")):
        rows = read(f)
        for key in sorted({r["impl"] for r in rows} & {r["impl"] for r in base}):
            for ep in EPS:
                a, b = (st.median(r["rps"] for r in x if r["impl"] == key and r["endpoint"] == ep) for x in (rows, base))
                out.append({"session": f.name.removesuffix("-throughput.jsonl"), "impl": key, "endpoint": ep, "rps_main": round(b), "rps_session": round(a), "ratio": round(a / b, 3)})
    return out


def write(name, rows):
    if rows:
        with open(OUT / name, "w", newline="") as f:
            w = csv.DictWriter(f, rows[0], lineterminator="\n")
            w.writeheader()
            w.writerows(rows)


def med(rows, k):
    return st.median(r[k] for r in rows)


def throughput():
    data, out = load("throughput"), []
    for ep in EPS:
        for key, (lang, label, kind, _) in IMPLS.items():
            rs = [r for r in data if r["impl"] == key and r["endpoint"] == ep]
            if not rs:
                continue
            rps = [r["rps"] for r in rs]
            out.append({"endpoint": ep, "impl": key, "label": label, "language": lang, "kind": kind, "runs": len(rs),
                        "rps_median": round(st.median(rps)), "rps_min": round(min(rps)), "rps_max": round(max(rps)),
                        "spread_pct": round((max(rps) - min(rps)) / st.median(rps) * 100, 1),
                        "p50_ms": round(med(rs, "p50_ms"), 2), "p95_ms": round(med(rs, "p95_ms"), 2), "p99_ms": round(med(rs, "p99_ms"), 2),
                        "server_cpu_us_per_req": round(med(rs, "server_cpu_us_per_req"), 1),
                        "server_core_busy": round(med([{"v": r["core_busy"][0]} for r in rs], "v"), 2),
                        "data_core_busy": round(med([{"v": r["core_busy"][1]} for r in rs], "v"), 2),
                        "loadgen_cores_used": round(st.median(r["loadgen_cpu_s"] / r["duration_s"] for r in rs), 2),
                        "pss_mb": round(med(rs, "pss_mb"), 1), "errors": sum(r["err_status"] + r["err_socket"] for r in rs),
                        "max_steal": max(r["steal"] for r in rs)})
    return out


def latency():
    data, out = load("latency"), []
    for key, (lang, label, kind, _) in IMPLS.items():
        rs = [r for r in data if r["impl"] == key]
        if rs:
            out.append({"impl": key, "label": label, "language": lang, "kind": kind, "runs": len(rs), "rate": rs[0]["rate"], "requests": sum(r["requests"] for r in rs),
                        **{n: round(med(rs, s), 2) for n, s in (("p50_ms", "50th_ms"), ("p95_ms", "95th_ms"), ("p99_ms", "99th_ms"), ("max_ms", "max_ms"))},
                        "p99_min_ms": round(min(r["99th_ms"] for r in rs), 2), "p99_max_ms": round(max(r["99th_ms"] for r in rs), 2),
                        "server_cpu_util_pct": round(med(rs, "server_cpu_util") * 100, 1), "success_min": min(r["success"] for r in rs)})
    return out


def startup():
    data, tp, out = load("startup"), load("throughput"), []
    for key, (lang, label, kind, _) in IMPLS.items():
        rs = [r for r in data if r["impl"] == key]
        peak = [max(r["pss_mb"] for r in tp if r["impl"] == key and r["round"] == n) for n in sorted({r["round"] for r in tp if r["impl"] == key})]
        if rs:
            out.append({"impl": key, "label": label, "language": lang, "kind": kind, "runs": len(rs), "startup_ms_median": round(med(rs, "startup_ms")),
                        "startup_ms_min": round(min(r["startup_ms"] for r in rs)), "startup_ms_max": round(max(r["startup_ms"] for r in rs)),
                        "idle_mb": round(med(rs, "idle_pss_mb"), 1), "loaded_mb": round(st.median(peak), 1) if peak else ""})
    return out


if __name__ == "__main__":
    write("summary.csv", throughput())
    write("latency.csv", latency())
    write("startup.csv", startup())
    steady = {r["impl"]: r["rps_median"] for r in throughput() if r["endpoint"] == "json"}
    write("coldstart.csv", [{"impl": r["impl"], "label": IMPLS[r["impl"]][1], "elapsed_s": r["window"] * r["window_s"], "rps": round(r["rps"]),
                             "pct_of_steady": round(r["rps"] / steady[r["impl"]] * 100, 1)} for r in load("coldstart")])
    write("controls.csv", controls())
    for name in sorted({r["session"] for r in controls()}):
        x = [r["ratio"] for r in controls() if r["session"] == name]
        print(f"追加測定 {name}: 基準の実装は本測定の {st.median(x):.2f} 倍 (範囲 {min(x):.2f}〜{max(x):.2f})")
    speed = sorted(r["machine_speed"] for p in ("throughput", "latency") for r in load(p))
    print(f"マシンの速さの揺れ: 中央値を1として {speed[0] / st.median(speed):.2f}〜{speed[-1] / st.median(speed):.2f}")
    print("エラーのあった測定:", [r for r in throughput() if r["errors"]] or "なし")

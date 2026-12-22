#!/usr/bin/env python3
"""集計済み CSV からグラフ (docs/charts/*.png) と docs/02_測定結果.md を作る。matplotlib が必要"""
import csv, json, re, time
import matplotlib
matplotlib.use("Agg")
import matplotlib.pyplot as plt
from matplotlib.lines import Line2D
from matplotlib.patches import Patch
from impls import ROOT
from summarize import EPS

CHARTS = ROOT / "docs/charts"
INK, SUB, GRID, KIND = "#191919", "#666666", "#e6e6e6", {"raw": "#f47230", "fw": "#257de0"}
KIND_LABEL = {"raw": "標準機能・薄い層", "fw": "フレームワーク"}
EP_TITLE = {"json": "小さなJSONの応答 (GET /json)", "items": "大きなJSONの応答 約120KB (GET /items)", "orders": "POSTの受信と検証 (POST /orders)",
            "db": "PostgreSQL 1行読み取り (GET /db/{id})", "cache": "Redis 1件読み取り (GET /cache/{id})"}
plt.rcParams.update({"font.family": ["DejaVu Sans", "IPAPGothic"], "font.size": 10, "text.color": INK, "axes.labelcolor": SUB, "xtick.color": SUB,
                     "ytick.color": INK, "axes.edgecolor": GRID, "savefig.dpi": 160, "figure.facecolor": "white"})


def mb(v):
    """四捨五入 (Python の書式指定は 32.5 を 32 にするため、結果ページの表示とそろえる)"""
    return f"{int(v + 0.5)}"


def read(name):
    rows = list(csv.DictReader(open(ROOT / "results" / name)))
    for r in rows:
        for k, v in r.items():
            try:
                r[k] = float(v)
            except ValueError:
                pass
    return rows


def frame(n, title, sub, w=9.0, row=0.36):
    fig, ax = plt.subplots(figsize=(w, n * row + 1.5))
    top = 1 - 0.95 / fig.get_figheight()
    fig.subplots_adjust(left=0.235, right=0.93, top=top, bottom=0.5 / fig.get_figheight())
    fig.text(0.02, 1 - 0.32 / fig.get_figheight(), title, fontsize=13.5, weight="bold")
    fig.text(0.02, 1 - 0.58 / fig.get_figheight(), sub, fontsize=9, color=SUB)
    for s in ("top", "right", "left"):
        ax.spines[s].set_visible(False)
    ax.tick_params(length=0)
    ax.set_axisbelow(True)
    return fig, ax


def legend(ax, handles):
    ax.legend(handles=handles, loc="lower right", bbox_to_anchor=(1.0, 1.0), ncol=len(handles), frameon=False, fontsize=9, handlelength=1.1, borderaxespad=0.1)


def save(fig, name):
    CHARTS.mkdir(parents=True, exist_ok=True)
    fig.savefig(CHARTS / name)
    plt.close(fig)


def chart_throughput(rows, ep):
    rows = sorted((r for r in rows if r["endpoint"] == ep), key=lambda r: r["rps_median"])
    fig, ax = frame(len(rows), EP_TITLE[ep], "1秒あたりの処理件数。サーバーは1コア、64接続。棒は中央値、細線は5回の最小〜最大")
    y = range(len(rows))
    v = [r["rps_median"] for r in rows]
    ax.barh(y, v, height=0.6, color=[KIND[r["kind"]] for r in rows])
    for i, r in zip(y, rows):
        ax.plot([r["rps_min"], r["rps_max"]], [i, i], color=INK, lw=1)
        ax.text(max(r["rps_max"], r["rps_median"]) + max(v) * 0.008, i, f"{r['rps_median']:,.0f}", va="center", fontsize=9)
    ax.set_yticks(list(y), [r["label"] for r in rows])
    ax.set_xticks([])
    ax.spines["bottom"].set_visible(False)
    ax.set_xlim(0, max(v) * 1.1)
    ax.set_ylim(-0.6, len(rows) - 0.4)
    legend(ax, [Patch(color=KIND[k], label=KIND_LABEL[k]) for k in ("fw", "raw")])
    save(fig, f"throughput_{ep}.png")


def chart_latency(rows):
    rows = sorted(rows, key=lambda r: -r["p99_ms"])
    fig, ax = frame(len(rows), "毎秒100件の一定負荷での応答時間 (GET /db/{id})", "単位 ms、対数目盛。左の点が p50、右の点が p99 (3回の中央値)")
    for i, r in enumerate(rows):
        ax.plot([r["p50_ms"], r["p99_ms"]], [i, i], color="#c9c9c9", lw=2, zorder=1)
        ax.scatter(r["p50_ms"], i, s=48, color="#257de0", zorder=2)
        ax.scatter(r["p99_ms"], i, s=48, color="#f47230", zorder=2)
        ax.annotate(f"{r['p99_ms']:.1f}", (r["p99_ms"], i), xytext=(8, 0), textcoords="offset points", va="center", fontsize=9)
        ax.annotate(f"{r['p50_ms']:.1f}", (r["p50_ms"], i), xytext=(-8, 0), textcoords="offset points", va="center", ha="right", fontsize=9)
    ax.set_yticks(range(len(rows)), [r["label"] for r in rows])
    log_axis(ax, min(r["p50_ms"] for r in rows) / 1.5, max(r["p99_ms"] for r in rows) * 1.5, lambda t: f"{t:g} ms")
    legend(ax, [Line2D([], [], marker="o", ls="", color="#257de0", label="p50"), Line2D([], [], marker="o", ls="", color="#f47230", label="p99")])
    save(fig, "latency_db.png")


def log_axis(ax, lo, hi, fmt):
    ax.set_xscale("log")
    ax.set_xlim(lo, hi)
    ticks = [m * 10 ** e for e in range(-2, 6) for m in (1, 3) if lo <= m * 10 ** e <= hi]
    ax.set_xticks(ticks, [fmt(t) for t in ticks])
    ax.minorticks_off()
    ax.grid(axis="x", color=GRID, lw=0.8)


def chart_startup(rows):
    rows = sorted(rows, key=lambda r: -r["startup_ms_median"])
    fig, ax = frame(len(rows), "起動から最初の応答までの時間", "対数目盛。点は5回の中央値、細線は最小〜最大。ディスクキャッシュが温まった状態、1コア")
    for i, r in enumerate(rows):
        ax.plot([r["startup_ms_min"], r["startup_ms_max"]], [i, i], color="#8a8a8a", lw=1.2, zorder=1)
        ax.scatter(r["startup_ms_median"], i, s=52, color=KIND[r["kind"]], zorder=2)
        t = r["startup_ms_median"]
        ax.annotate(f"{t / 1000:.1f} 秒" if t >= 1000 else f"{t:.0f} ms", (r["startup_ms_max"], i), xytext=(9, 0), textcoords="offset points", va="center", fontsize=9)
    ax.set_yticks(range(len(rows)), [r["label"] for r in rows])
    log_axis(ax, min(r["startup_ms_min"] for r in rows) / 1.4, max(r["startup_ms_max"] for r in rows) * 2, lambda t: f"{t / 1000:g} 秒" if t >= 1000 else f"{t:g} ms")
    legend(ax, [Line2D([], [], marker="o", ls="", color=KIND[k], label=KIND_LABEL[k]) for k in ("fw", "raw")])
    save(fig, "startup.png")


def chart_memory(rows):
    rows = sorted(rows, key=lambda r: -r["loaded_mb"])
    fig, ax = frame(len(rows), "メモリ使用量", "単位 MB (PSS、全プロセス合計)。起動直後と、5種の負荷をかけた後の最大値")
    hi = max(r["loaded_mb"] for r in rows)
    for i, r in enumerate(rows):
        a, b = r["idle_mb"], r["loaded_mb"]
        ax.plot([a, b], [i, i], color="#c9c9c9", lw=2, zorder=1)
        ax.scatter(a, i, s=48, facecolor="white", edgecolor="#257de0", lw=1.8, zorder=2)
        ax.scatter(b, i, s=48, color="#257de0", zorder=3)
        ax.annotate(mb(b), (max(a, b), i), xytext=(9, 0), textcoords="offset points", va="center", fontsize=9)
    ax.set_yticks(range(len(rows)), [r["label"] for r in rows])
    ax.set_xlim(0, hi * 1.1)
    ax.grid(axis="x", color=GRID, lw=0.8)
    legend(ax, [Line2D([], [], marker="o", ls="", markerfacecolor="white", color="#257de0", label="起動直後"), Line2D([], [], marker="o", ls="", color="#257de0", label="負荷後")])
    save(fig, "memory.png")


def chart_coldstart(rows):
    keys = list(dict.fromkeys(r["label"] for r in rows))
    fig, axes = plt.subplots(1, len(keys), figsize=(11, 2.9), sharey=True)
    fig.subplots_adjust(left=0.06, right=0.985, top=0.68, bottom=0.17, wspace=0.14)
    fig.text(0.012, 0.92, "起動直後からの速度の立ち上がり (GET /json)", fontsize=13.5, weight="bold")
    fig.text(0.012, 0.835, "慣らしを終えたときの速度を100%とした割合。横軸は負荷をかけ始めてからの秒数。Java は60秒、他は30秒まで", fontsize=9, color=SUB)
    for ax, k in zip(axes, keys):
        rs = [r for r in rows if r["label"] == k]
        ax.axhline(100, color=SUB, lw=1, ls=(0, (6, 4)))
        ax.plot([r["elapsed_s"] for r in rs], [r["pct_of_steady"] for r in rs], color="#257de0", lw=2)
        ax.set_title(k, fontsize=9.5, loc="left", color=INK)
        ax.set_ylim(0, max(125, max(r["pct_of_steady"] for r in rows) + 5))
        ax.set_xlim(0, 62)
        ax.set_xticks([0, 20, 40, 60])
        ax.set_yticks([0, 50, 100], ["0%", "50%", "100%"])
        ax.grid(axis="y", color=GRID, lw=0.8)
        ax.tick_params(length=0, labelcolor=SUB)
        for s in ("top", "right", "left"):
            ax.spines[s].set_visible(False)
    save(fig, "coldstart.png")


def table(head, rows):
    return "\n".join(["| " + " | ".join(head) + " |", "|" + "|".join([" --- "] + [" ---: "] * (len(head) - 1)) + "|"] + ["| " + " | ".join(map(str, r)) + " |" for r in rows])


def markdown(tp, lat, su, cold):
    out = ["# 測定結果", "", "このファイルは `bench/report.py` が `results/*.csv` から作ります。手で直さないでください。", "",
           "条件は [01_測定方法](01_測定方法.md)、読み取れることは [03_考察](03_考察.md) にまとめています。最大スループットは5回、応答時間は3回、起動時間は5回の中央値です。", ""]
    out += ["## 最大スループット", "", "サーバーを1コアに固定し、64本の接続から休みなくリクエストを送ったときの値です。",
            "p50〜p99 は処理能力の限界まで負荷をかけた状態の値なので、待ち行列の時間を含みます (wrk の補正込み)。通常の負荷での応答時間は「一定負荷での応答時間」を見てください。", ""]
    for ep in EPS:
        rs = sorted((r for r in tp if r["endpoint"] == ep), key=lambda r: -r["rps_median"])
        out += [f"### {EP_TITLE[ep]}", "", f"![{EP_TITLE[ep]}](charts/throughput_{ep}.png)", "",
                table(["実装", "件/秒", "最小〜最大", "p50 ms", "p95 ms", "p99 ms", "CPU μs/件"],
                      [(r["label"], f"{r['rps_median']:,.0f}", f"{r['rps_min']:,.0f}〜{r['rps_max']:,.0f}", f"{r['p50_ms']:.2f}", f"{r['p95_ms']:.2f}", f"{r['p99_ms']:.2f}", f"{r['server_cpu_us_per_req']:,.0f}") for r in rs]), ""]
    out += ["## 一定負荷での応答時間", "", f"毎秒 {lat[0]['rate']:.0f} 件の一定間隔で `GET /db/{{id}}` を送ったときの応答時間です。どの実装も処理しきれる負荷です。", "",
            "![一定負荷での応答時間](charts/latency_db.png)", "",
            table(["実装", "p50 ms", "p95 ms", "p99 ms", "p99 の最小〜最大", "CPU 使用率"],
                  [(r["label"], f"{r['p50_ms']:.2f}", f"{r['p95_ms']:.2f}", f"{r['p99_ms']:.2f}", f"{r['p99_min_ms']:.2f}〜{r['p99_max_ms']:.2f}", f"{r['server_cpu_util_pct']:.0f}%") for r in sorted(lat, key=lambda r: r["p99_ms"])]), ""]
    out += ["## 起動時間とメモリ", "", "![起動時間](charts/startup.png)", "", "![メモリ使用量](charts/memory.png)", "",
            table(["実装", "起動時間 ms", "最小〜最大", "起動直後 MB", "負荷後 MB"],
                  [(r["label"], f"{r['startup_ms_median']:,.0f}", f"{r['startup_ms_min']:,.0f}〜{r['startup_ms_max']:,.0f}", mb(r["idle_mb"]), mb(r["loaded_mb"])) for r in sorted(su, key=lambda r: r["startup_ms_median"])]), ""]
    if cold:
        out += ["## 起動直後の立ち上がり", "", "![起動直後の立ち上がり](charts/coldstart.png)", "", "1回だけの測定です。数値は [`results/coldstart.csv`](../results/coldstart.csv) にあります。", ""]
    (ROOT / "docs/02_測定結果.md").write_text("\n".join(out))


def readme(tp, lat, su):
    """README.md の一覧表だけを差し替える。文章は手書き"""
    by = lambda ep: {r["impl"]: r for r in tp if r["endpoint"] == ep}
    j, d, l, s = by("json"), by("db"), {r["impl"]: r for r in lat}, {r["impl"]: r for r in su}
    rows = [(d[k]["label"], f"{j[k]['rps_median']:,.0f}", f"{d[k]['rps_median']:,.0f}", f"{l[k]['p99_ms']:.1f}", f"{s[k]['startup_ms_median']:,.0f}", mb(s[k]['loaded_mb']))
            for k in sorted(d, key=lambda k: -d[k]["rps_median"])]
    p, a, b = ROOT / "README.md", "<!-- 一覧表ここから -->", "<!-- 一覧表ここまで -->"
    t = p.read_text()
    p.write_text(t[:t.index(a) + len(a)] + "\n\n" + table(["実装", "小さなJSON 件/秒", "DB読み取り 件/秒", "応答時間 p99 ms", "起動 ms", "メモリ MB"], rows) + "\n\n" + t[t.index(b):])


def site(tp, lat, su, cold):
    """GitHub Pages で公開する結果ページ (site/index.html)。まとめの文章は bench/site_lead.html に書く"""
    env = json.loads((ROOT / "results/environment.json").read_text())
    m = env["machine"]
    ver = lambda s: re.search(r"\d+(\.\d+)+", s).group(0)
    names = [f"{k} {ver(v)}" for part in ("runtimes", "frameworks", "services") for k, v in env[part].items()]
    raw = [json.loads(l) for l in (ROOT / "results/raw/throughput.jsonl").read_text().splitlines()]
    d = time.gmtime(max(r["ts"] for r in raw))
    data = json.dumps({"throughput": tp, "latency": lat, "startup": su, "coldstart": cold}, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    html = (ROOT / "bench/site_template.html").read_text()
    for k, v in {"__DATE__": f"{d.tm_year}年{d.tm_mon}月{d.tm_mday}日", "__LEAD__": (ROOT / "bench/site_lead.html").read_text().strip(),
                 "__MACHINE__": f"クラウド上の仮想マシン ({m['cpu']}、{m['vcpus']} vCPU、メモリ {m['memory_gb']:.0f} GB、{m['os']})",
                 "__VERSIONS__": "、".join(names), "__DATA__": data}.items():
        html = html.replace(k, v)
    (ROOT / "site").mkdir(exist_ok=True)
    (ROOT / "site/index.html").write_text(html)


if __name__ == "__main__":
    tp, lat, su, cold = (read(f) for f in ("summary.csv", "latency.csv", "startup.csv", "coldstart.csv"))
    for ep in EPS:
        chart_throughput(tp, ep)
    chart_latency(lat)
    chart_startup(su)
    chart_memory(su)
    chart_coldstart(cold)
    markdown(tp, lat, su, cold)
    readme(tp, lat, su)
    site(tp, lat, su, cold)
    print("docs/charts、docs/02_測定結果.md、README.md の表、site/index.html を更新しました")

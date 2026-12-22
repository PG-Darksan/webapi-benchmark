"""サーバーの起動・停止と、プロセス木の CPU 時間・メモリの計測"""
import http.client, os, pathlib, signal, socket, subprocess, time
from impls import ENV, IMPLS, PORT, RUN

TICK = os.sysconf("SC_CLK_TCK")
SERVER_CPU, DATA_CPU, LOAD_CPUS = "0", "1", "2,3"


def descendants(pids):
    kids = {}
    for p in pathlib.Path("/proc").iterdir():
        if p.name.isdigit():
            try:
                kids.setdefault(int((p / "stat").read_text().rpartition(")")[2].split()[1]), []).append(int(p.name))
            except (FileNotFoundError, ProcessLookupError):
                pass
    out, todo = [], list(pids)
    while todo:
        p = todo.pop()
        out.append(p)
        todo += kids.get(p, [])
    return out


def cpu_seconds(pids):
    """(user, sys) の合計秒"""
    u = s = 0
    for p in descendants(pids):
        try:
            f = pathlib.Path(f"/proc/{p}/stat").read_text().rpartition(")")[2].split()
            u += int(f[11]); s += int(f[12])
        except (FileNotFoundError, ProcessLookupError):
            pass
    return u / TICK, s / TICK


def pss_mb(pids):
    """共有ページを按分したメモリ使用量 (PSS) の合計"""
    kb = 0
    for p in descendants(pids):
        try:
            for line in pathlib.Path(f"/proc/{p}/smaps_rollup").read_text().splitlines():
                if line.startswith("Pss:"):
                    kb += int(line.split()[1])
        except (FileNotFoundError, ProcessLookupError):
            pass
    return kb / 1024


def core_times():
    """コアごとの (busy, steal, total)"""
    out = []
    for line in open("/proc/stat"):
        if line.startswith("cpu") and line[3].isdigit():
            v = [int(x) for x in line.split()[1:9]]
            out.append((sum(v) - v[3] - v[4], v[7], sum(v)))
    return out


def machine_speed():
    """サーバー用コアで決まった計算をして速さを測る (回/ms)。仮想マシンの速さは時間とともに変わるので、その揺れの目安にする"""
    before = os.sched_getaffinity(0)
    os.sched_setaffinity(0, {int(SERVER_CPU)})
    try:
        t, x = time.perf_counter(), 1
        for _ in range(1_000_000):
            x = (x * 1103515245 + 12345) & 0x7FFFFFFF
        return round(1000 / (time.perf_counter() - t), 1)
    finally:
        os.sched_setaffinity(0, before)


def core_usage(a, b):
    busy = [round((y[0] - x[0]) / max(1, y[2] - x[2]), 3) for x, y in zip(a, b)]
    steal = sum(y[1] - x[1] for x, y in zip(a, b)) / max(1, sum(y[2] - x[2] for x, y in zip(a, b)))
    return busy, round(steal, 4)


def request(method, path, body=None):
    c = http.client.HTTPConnection("127.0.0.1", PORT, timeout=10)
    try:
        c.request(method, path, body, {"Content-Type": "application/json"} if body is not None else {})
        r = c.getresponse()
        return r.status, r.getheader("content-type"), r.read()
    finally:
        c.close()


class Server:
    def __init__(self, key):
        self.key, self.spec = key, IMPLS[key][3]

    def __enter__(self):
        RUN.mkdir(parents=True, exist_ok=True)
        with socket.socket() as s:
            if s.connect_ex(("127.0.0.1", PORT)) == 0:
                raise RuntimeError(f"port {PORT} は使用中")
        if "prepare" in self.spec:
            self.spec["prepare"]()
        self.log = open(RUN / f"{self.key}.log", "w")
        t0 = time.perf_counter()
        self.procs = [subprocess.Popen(["taskset", "-c", SERVER_CPU, *cmd], cwd=self.spec["cwd"], env={**ENV, **self.spec.get("env", {})},
                                       stdout=self.log, stderr=self.log, start_new_session=True) for cmd in self.spec["cmds"]]
        self.pids = [p.pid for p in self.procs]
        try:
            while True:
                if any(p.poll() is not None for p in self.procs):
                    raise RuntimeError(f"{self.key} が起動しませんでした: {RUN / (self.key + '.log')}")
                try:
                    if request("GET", "/json")[0] == 200:
                        break
                except (OSError, http.client.HTTPException):
                    pass
                if time.perf_counter() - t0 > 60:
                    raise RuntimeError(f"{self.key} の起動が 60 秒を超えました")
                time.sleep(0.002)
        except BaseException:
            self.__exit__()
            raise
        self.startup_s = time.perf_counter() - t0
        return self

    def __exit__(self, *_):
        for p in reversed(self.procs):
            for sig in (signal.SIGTERM, signal.SIGKILL):
                try:
                    os.killpg(p.pid, sig)
                    p.wait(5)
                    break
                except ProcessLookupError:
                    break
                except subprocess.TimeoutExpired:
                    pass
        self.log.close()
        for _ in range(500):
            with socket.socket() as s:
                if s.connect_ex(("127.0.0.1", PORT)) != 0:
                    return
            time.sleep(0.01)

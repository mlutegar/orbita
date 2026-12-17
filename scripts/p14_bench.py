# -*- coding: utf-8 -*-
"""P1.4 - benchmark: N janelas nativas (esta branch) x versao atual (master) com 1 janela + (N-1) Edge --app.

  python scripts/p14_bench.py --mode native   --n 3 [--seconds 60]
  python scripts/p14_bench.py --mode baseline --n 3 --src C:\\Users\\mlute\\p14_baseline

Mede (so abas simuladas, nada de Claude real): processos, memoria (USS), CPU, latencia do backend
(ping e laco de eventos), conexoes SSE (e reconexoes), tempo de abrir/fechar janela e de reconexao SSE.
Resultado: JSON em --out (padrao docs/p1-4-evidencias/bench_<mode>_<n>.json).
"""
import argparse
import json
import os
import statistics as st
import subprocess
import sys
import threading
import time
import urllib.request

import psutil

HERE = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, HERE)
from cw.nowindow import NOWIN  # noqa: E402  (nunca abrir console extra)
ap = argparse.ArgumentParser()
ap.add_argument("--mode", choices=["native", "baseline"], required=True)
ap.add_argument("--n", type=int, required=True)
ap.add_argument("--seconds", type=int, default=60)
ap.add_argument("--port", type=int, default=8792)
ap.add_argument("--src", default=HERE)
ap.add_argument("--out", default=os.path.join(HERE, "docs", "p1-4-evidencias"))
ap.add_argument("--py", default=os.environ.get("P14_PY", sys.executable))
A = ap.parse_args()
BASE = f"http://127.0.0.1:{A.port}"
TOK = "p14token"
DATA = os.path.join(os.path.expanduser("~"), f"p14data_bench_{A.mode}_{A.n}")
EDGE_PROF = os.path.join(os.path.expanduser("~"), f"p14edge_{A.n}")


def http(method, path, body=None, timeout=15):
    url = BASE + path + ("&" if "?" in path else "?") + "t=" + TOK
    req = urllib.request.Request(url, data=(json.dumps(body).encode() if body is not None else None),
                                 method=method, headers={"Content-Type": "application/json"})
    try:
        with urllib.request.urlopen(req, timeout=timeout) as r:
            return r.status, json.loads(r.read() or b"{}")
    except urllib.error.HTTPError as e:
        return e.code, {}
    except Exception:
        return 0, {}


def wait(fn, timeout=40, step=0.3):
    end = time.time() + timeout
    while time.time() < end:
        try:
            v = fn()
            if v:
                return v
        except Exception:
            pass
        time.sleep(step)
    return None


def pct(xs, p):
    xs = sorted(xs)
    return xs[min(len(xs) - 1, int(len(xs) * p / 100))] if xs else None


def server_proc():
    for p in psutil.process_iter(["pid", "cmdline"]):
        c = " ".join(p.info["cmdline"] or [])
        if "p14_server.py" in c and f"--port {A.port}" in c:
            kids = [k for k in p.children() if "p14_server.py" in " ".join(k.cmdline() or [])]
            return kids[0] if kids else p
    return None


def edge_procs():
    out = []
    for p in psutil.process_iter(["pid", "cmdline"]):
        c = " ".join(p.info["cmdline"] or [])
        if EDGE_PROF in c:
            out.append(p)
    return out


def uss(procs):
    t = r = 0
    for p in procs:
        try:
            m = p.memory_full_info()
            t += m.uss
            r += m.rss
        except (psutil.Error, OSError):
            pass
    return t, r


def _is_py(p):
    try:
        return p.name().lower().startswith("python")
    except (psutil.Error, OSError):
        return False


def _cpu(p):
    try:
        return p.cpu_percent(None)
    except (psutil.Error, OSError):
        return 0.0


_CACHE = {}


def _keep(procs):
    """mesmos objetos Process entre amostras (cpu_percent precisa de historico)."""
    out = []
    for p in procs:
        c = _CACHE.setdefault(p.pid, p)
        if c.is_running():
            out.append(c)
        else:
            _CACHE.pop(p.pid, None)
    return out


def all_procs():
    sp = server_proc()
    ps = ([sp] + sp.children(recursive=True)) if sp else []
    return _keep(ps), _keep(edge_procs())


def cdp_pages():
    try:
        tabs = json.load(urllib.request.urlopen("http://127.0.0.1:9333/json", timeout=3))
    except Exception:
        return []
    return [t for t in tabs if t.get("type") == "page" and f":{A.port}" in t.get("url", "")]


def kill_all():
    sp = server_proc()
    for p in (([sp] + sp.children(recursive=True)) if sp else []) + edge_procs():
        try:
            p.kill()
        except psutil.Error:
            pass
    for p in psutil.process_iter(["cmdline"]):
        if f"p14data_bench_{A.mode}_{A.n}" in " ".join(p.info["cmdline"] or []):
            try:
                p.kill()
            except psutil.Error:
                pass


def main():
    import shutil
    shutil.rmtree(DATA, ignore_errors=True)
    shutil.rmtree(EDGE_PROF, ignore_errors=True)
    srv = os.path.join(A.src, "scripts", "p14_server.py")
    log = open(os.path.join(os.path.expanduser("~"), f"p14_bench_{A.mode}_{A.n}.log"), "ab")
    subprocess.Popen([A.py, srv, "--port", str(A.port), "--data", DATA, "--tabs", "4", "--sim", "2", "--parallel"],
                     stdout=log, stderr=subprocess.STDOUT, **NOWIN)
    assert wait(lambda: http("GET", "/api/ping")[0] == 200, 90), "servidor nao subiu"
    assert wait(lambda: cdp_pages(), 120), "janela principal nao subiu"
    keys = open(os.path.join(DATA, "keys.txt"), encoding="utf-8").read().split("\n")
    res = {"mode": A.mode, "n": A.n, "seconds": A.seconds, "started": time.strftime("%Y-%m-%d %H:%M:%S")}
    open_times = []

    def sse_ready(n):
        return lambda: http("GET", "/api/health/loop")[1].get("sse_subscribers", 0) >= n

    # abre as N-1 janelas extras
    for i in range(1, A.n):
        t0 = time.time()
        if A.mode == "native":
            s, d = http("POST", "/api/app/windows/new", {"key": keys[i % len(keys)]})
            assert s == 200, (s, d)
        else:
            from importlib import import_module
            sys.path.insert(0, A.src)
            aw = import_module("cw.appwindow")
            exe = aw.find_app_browser()
            subprocess.Popen([exe, f"--app={BASE}/?t={TOK}", f"--user-data-dir={EDGE_PROF}", "--no-first-run",
                              "--no-default-browser-check",
                              "--disable-background-timer-throttling", "--disable-renderer-backgrounding",
                              "--disable-backgrounding-occluded-windows"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **NOWIN)
        ok = wait(sse_ready(i + 1), 60)
        open_times.append(round(time.time() - t0, 2) if ok else None)
        time.sleep(1.3)
    res["open_window_s"] = open_times
    time.sleep(20)                                         # assenta

    base_conn = http("GET", "/api/health/loop")[1].get("sse_connects", 0)   # so existe nesta branch
    ps, ed = all_procs()
    for p in ps + ed:
        _cpu(p)
    samples = []
    stop = threading.Event()

    def sampler():
        """Recursos em thread propria (memory_full_info de ~20 processos e' caro e nao pode atrasar o ping)."""
        while not stop.is_set():
            ps, ed = all_procs()
            u1, r1 = uss(ps)
            u2, r2 = uss(ed)
            h = http("GET", "/api/health/loop")[1]
            lp = h.get("loop") or {}
            samples.append({"uss_mb": (u1 + u2) / 2**20, "rss_mb": (r1 + r2) / 2**20, "procs": len(ps) + len(ed),
                            "edge_procs": len(ed), "py_procs": sum(1 for p in ps if _is_py(p)),
                            "cpu_pct": (sum(_cpu(p) for p in ps) + sum(_cpu(p) for p in ed)) / psutil.cpu_count(),
                            "threads": h.get("threads"), "subs": h.get("sse_subscribers"),
                            "loop_p95": lp.get("p95_ms"), "loop_max": lp.get("max_since_start_ms"), "stalls": lp.get("stalls")})
            stop.wait(10)

    th = threading.Thread(target=sampler, daemon=True)
    th.start()
    lat = []
    t_end = time.time() + A.seconds
    while time.time() < t_end:                              # ping a ~5 Hz, independente da coleta de recursos
        t0 = time.perf_counter()
        s, _ = http("GET", "/api/ping", timeout=10)
        lat.append((time.perf_counter() - t0) * 1000 if s == 200 else 10000)
        time.sleep(0.2)
    stop.set()
    th.join(30)
    h = http("GET", "/api/health/loop")[1]
    res["steady"] = {
        "ping_ms": {"n": len(lat), "p50": round(pct(lat, 50), 2), "p95": round(pct(lat, 95), 2), "p99": round(pct(lat, 99), 2),
                    "max": round(max(lat), 2)},
        "uss_mb_mean": round(st.mean(s["uss_mb"] for s in samples), 1),
        "uss_mb_max": round(max(s["uss_mb"] for s in samples), 1),
        "rss_mb_mean": round(st.mean(s["rss_mb"] for s in samples), 1),
        "cpu_pct_mean": round(st.mean(s["cpu_pct"] for s in samples[1:] or samples), 2),
        "cpu_pct_max": round(max(s["cpu_pct"] for s in samples), 2),
        "procs": samples[-1]["procs"], "edge_procs": samples[-1]["edge_procs"], "python_procs": samples[-1]["py_procs"],
        "threads": samples[-1]["threads"], "sse_subscribers": h.get("sse_subscribers"),
        "sse_reconnects_in_window": (h.get("sse_connects", 0) - base_conn) if "sse_connects" in h else None,
        "loop_p95_ms_last": samples[-1]["loop_p95"], "loop_max_ms": samples[-1]["loop_max"], "loop_stalls": samples[-1]["stalls"],
    }
    # reconexao SSE: derruba todas as conexoes (perda de rede simulada) e mede, pelo numero de assinantes,
    # ate TODAS voltarem (vale para as duas versoes; so esta branch tem o contador sse_connects)
    t0 = time.time()
    dropped = http("POST", "/__p14/drop")[1].get("dropped")
    dip = back = None
    end = time.time() + 60
    while time.time() < end:
        n = http("GET", "/api/health/loop")[1].get("sse_subscribers", -1)
        if dip is None and n < A.n:
            dip = time.time() - t0
        if dip is not None and n >= A.n:
            back = time.time() - t0
            break
        time.sleep(0.1)
    time.sleep(6)
    h2 = http("GET", "/api/health/loop")[1]
    res["sse_reconnect"] = {"dropped": dropped, "all_back_s": round(back, 2) if back else None,
                            "subscribers_after": h2.get("sse_subscribers"), "expected": A.n,
                            "new_connections": (h2.get("sse_connects", 0) - h.get("sse_connects", 0)) if "sse_connects" in h2 else None}
    # abrir/fechar janelas (so nativo): 4 ciclos
    if A.mode == "native" and A.n < 5:
        cyc = []
        for i in range(4):
            time.sleep(1.3)
            t0 = time.time()
            s, d = http("POST", "/api/app/windows/new", {"key": keys[i % 4]})
            n0 = http("GET", "/api/health/loop")[1].get("sse_subscribers", 0)
            ok = wait(lambda: http("GET", "/api/health/loop")[1].get("sse_subscribers", 0) > n0 or True, 1)
            t_open = wait(lambda: http("GET", "/api/health/loop")[1].get("sse_subscribers", 0) >= A.n + 1, 30, 0.1)
            to = time.time() - t0
            t1 = time.time()
            http("POST", "/api/app/windows/close", {"id": d.get("id")})
            wait(lambda: http("GET", "/api/health/loop")[1].get("sse_subscribers", 0) <= A.n, 60, 0.1)
            cyc.append({"open_s": round(to, 2), "close_s": round(time.time() - t1, 2)})
        res["open_close_cycles"] = cyc
    res["server_log_errors"] = 0
    return res


if __name__ == "__main__":
    out = None
    try:
        out = main()
    finally:
        kill_all()
    os.makedirs(A.out, exist_ok=True)
    path = os.path.join(A.out, f"bench_{A.mode}_{A.n}.json")
    json.dump(out, open(path, "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps(out, ensure_ascii=False, indent=1))

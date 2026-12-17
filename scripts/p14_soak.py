# -*- coding: utf-8 -*-
"""P1.4 - teste prolongado (soak) com varias janelas e sessoes simultaneas (simuladas).

  python scripts/p14_soak.py --mode native   --minutes 60 --windows 4 --port 8793
  python scripts/p14_soak.py --mode baseline --minutes 60 --windows 4 --port 8794 --src C:\\Users\\mlute\\p14_baseline

native   = esta branch: janela principal + (N-1) janelas nativas.
baseline = versao atual (master): 1 janela nativa + (N-1) janelas Edge --app (o que se faz hoje).
Carga: 4 abas executando em paralelo (eventos busy/assistant simulados), 1 cliente "celular" lendo o SSE
pelo IP de rede, perda de rede simulada (derruba todos os SSE) a cada 10 min e, no modo native, uma
janela extra abrindo/fechando a cada 3 min. Nada de Claude real.
Amostra a cada 30 s: processos, memoria (USS), CPU, handles, threads, SSE (assinantes/conexoes), atraso do
event loop e latencia do ping. Resultado: docs/p1-4-evidencias/soak_<mode>.json
"""
import argparse
import http.client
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
ap.add_argument("--minutes", type=float, default=60)
ap.add_argument("--windows", type=int, default=4)
ap.add_argument("--port", type=int, default=8793)
ap.add_argument("--src", default=HERE)
ap.add_argument("--out", default=os.path.join(HERE, "docs", "p1-4-evidencias"))
ap.add_argument("--py", default=os.environ.get("P14_PY", sys.executable))
A = ap.parse_args()
BASE = f"http://127.0.0.1:{A.port}"
TOK = "p14token"
DATA = os.path.join(os.path.expanduser("~"), f"p14data_soak_{A.mode}")
EDGE_PROF = os.path.join(os.path.expanduser("~"), f"p14edge_soak_{A.mode}")
STOP = threading.Event()
PHONE = {"events": 0, "reconnects": 0, "last": 0.0, "errors": 0}


def http_(method, path, body=None, timeout=15):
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


def lan_ip():
    for addrs in psutil.net_if_addrs().values():
        for ad in addrs:
            if ad.family.name == "AF_INET" and not ad.address.startswith(("127.", "169.254")):
                return ad.address
    return "127.0.0.1"


def phone_client(ip):
    """'Celular': assina o SSE pelo IP de rede (nao-loopback) e conta eventos; reconecta se cair."""
    first = True
    while not STOP.is_set():
        try:
            c = http.client.HTTPConnection(ip, A.port, timeout=40)
            c.request("GET", f"/api/events?t={TOK}")
            r = c.getresponse()
            if not first:
                PHONE["reconnects"] += 1
            first = False
            while not STOP.is_set():
                line = r.fp.readline()
                if not line:
                    break
                if line.startswith(b"data:"):
                    PHONE["events"] += 1
                    PHONE["last"] = time.time()
        except Exception:
            PHONE["errors"] += 1
            time.sleep(2)


def server_proc():
    for p in psutil.process_iter(["pid", "cmdline"]):
        c = " ".join(p.info["cmdline"] or [])
        if "p14_server.py" in c and f"--port {A.port}" in c:
            kids = []
            for k in p.children():
                try:
                    if "p14_server.py" in " ".join(k.cmdline() or []):
                        kids.append(k)
                except (psutil.Error, OSError):
                    pass
            return kids[0] if kids else p
    return None


def edge_procs():
    out = []
    for p in psutil.process_iter(["cmdline"]):
        try:
            if EDGE_PROF in " ".join(p.info["cmdline"] or []):
                out.append(p)
        except (psutil.Error, OSError):
            pass
    return out


_C = {}


def keep(ps):
    out = []
    for p in ps:
        c = _C.setdefault(p.pid, p)
        if c.is_running():
            out.append(c)
        else:
            _C.pop(p.pid, None)
    return out


def procs():
    sp = server_proc()
    return keep(([sp] + sp.children(recursive=True)) if sp else []), keep(edge_procs())


def uss(ps):
    t = 0
    for p in ps:
        try:
            t += p.memory_full_info().uss
        except (psutil.Error, OSError):
            pass
    return t / 2**20


def is_py(p):
    try:
        return p.name().lower().startswith("python")
    except (psutil.Error, OSError):
        return False


def cpu1(p):
    try:
        return p.cpu_percent(None)
    except (psutil.Error, OSError):
        return 0.0


def handles(ps):
    t = 0
    for p in ps:
        try:
            t += p.num_handles()
        except Exception:
            pass
    return t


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
        if f"p14data_soak_{A.mode}" in " ".join(p.info["cmdline"] or []):
            try:
                p.kill()
            except psutil.Error:
                pass


def main():
    import shutil
    shutil.rmtree(DATA, ignore_errors=True)
    shutil.rmtree(EDGE_PROF, ignore_errors=True)
    srv = os.path.join(A.src, "scripts", "p14_server.py")
    log = open(os.path.join(os.path.expanduser("~"), f"p14_soak_{A.mode}.log"), "ab")
    env = dict(os.environ, P14_CDP="9334" if A.mode == "baseline" else "9333")
    subprocess.Popen([A.py, srv, "--port", str(A.port), "--data", DATA, "--tabs", "4", "--sim", "2", "--parallel"],
                     stdout=log, stderr=subprocess.STDOUT, env=env, **NOWIN)
    assert wait(lambda: http_("GET", "/api/ping")[0] == 200, 90), "servidor nao subiu"
    time.sleep(10)
    keys = open(os.path.join(DATA, "keys.txt"), encoding="utf-8").read().split("\n")
    edge_exe = None
    if A.mode == "baseline":
        sys.path.insert(0, A.src)
        from cw import appwindow as aw
        edge_exe = aw.find_app_browser()
    for i in range(1, A.windows):
        if A.mode == "native":
            s, d = http_("POST", "/api/app/windows/new", {"key": keys[i % 4]})
            assert s == 200, (s, d)
        else:
            subprocess.Popen([edge_exe, f"--app={BASE}/?t={TOK}", f"--user-data-dir={EDGE_PROF}", "--no-first-run",
                              "--no-default-browser-check",
                              "--disable-background-timer-throttling", "--disable-renderer-backgrounding",
                              "--disable-backgrounding-occluded-windows"], stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **NOWIN)
        wait(lambda: http_("GET", "/api/health/loop")[1].get("sse_subscribers", 0) >= i + 1, 60)
        time.sleep(1.5)
    threading.Thread(target=phone_client, args=(lan_ip(),), daemon=True).start()
    time.sleep(20)

    t_start = time.time()
    t_end = t_start + A.minutes * 60
    rows, lat_bucket = [], []
    next_sample = next_drop = t_start
    next_drop += 600
    next_churn = t_start + 180
    expected_subs = A.windows + 1                      # janelas + cliente "celular"
    events = {"drops": 0, "drop_recovered": 0, "churn_cycles": 0, "churn_ok": 0}
    base_conn = http_("GET", "/api/health/loop")[1].get("sse_connects", 0)
    for p in sum(procs(), []):
        cpu1(p)
    while time.time() < t_end:
        t0 = time.perf_counter()
        s, _ = http_("GET", "/api/ping", timeout=10)
        lat_bucket.append((time.perf_counter() - t0) * 1000 if s == 200 else 10000)
        now = time.time()
        if now >= next_drop:                           # perda de rede simulada
            next_drop += 600
            events["drops"] += 1
            http_("POST", "/__p14/drop")
            ok = wait(lambda: http_("GET", "/api/health/loop")[1].get("sse_subscribers", 0) >= expected_subs, 90, 0.5)
            events["drop_recovered"] += 1 if ok else 0
        if A.mode == "native" and now >= next_churn:   # abre/fecha janela extra
            next_churn += 180
            events["churn_cycles"] += 1
            s, d = http_("POST", "/api/app/windows/new", {"key": keys[events["churn_cycles"] % 4]})
            if s == 200 and d.get("id"):
                time.sleep(6)
                s2, _ = http_("POST", "/api/app/windows/close", {"id": d["id"]})
                ok = wait(lambda: http_("GET", "/api/health/loop")[1].get("sse_subscribers", 0) <= expected_subs, 90, 0.5)
                events["churn_ok"] += 1 if (s2 == 200 and ok) else 0
        if now >= next_sample:
            next_sample += 30
            try:
              ps, ed = procs()
              h = http_("GET", "/api/health/loop")[1]
              lp = h.get("loop") or {}
              cp = {p.pid: cpu1(p) for p in ps + ed}
              rows.append({
                  "t_min": round((now - t_start) / 60, 1),
                  "uss_mb": round(uss(ps) + uss(ed), 1), "uss_server_mb": round(uss([p for p in ps if is_py(p)]), 1),
                  "cpu_server_pct": round(sum(cp[p.pid] for p in ps if is_py(p)), 2),   # % de UM nucleo, so o backend
                  "procs": len(ps) + len(ed), "py_procs": sum(1 for p in ps if is_py(p)),
                  "cpu_pct": round(sum(cp.values()) / psutil.cpu_count(), 2),
                  "handles": handles(ps + ed), "threads": h.get("threads"), "subs": h.get("sse_subscribers"),
                  "sse_connects": h.get("sse_connects"), "loop_p95_ms": lp.get("p95_ms"), "loop_max_ms": lp.get("max_since_start_ms"),
                  "stalls": lp.get("stalls"), "ping_p95_ms": round(sorted(lat_bucket)[int(len(lat_bucket) * .95)], 1) if lat_bucket else None,
                  "ping_max_ms": round(max(lat_bucket), 1) if lat_bucket else None,
                  "phone_events": PHONE["events"], "phone_reconnects": PHONE["reconnects"],
              })
            except (psutil.Error, OSError, KeyError) as e:   # a coleta nunca derruba o teste
                print('amostra ignorada:', repr(e)[:120], flush=True)
            lat_bucket = []
            if rows:
                print(json.dumps(rows[-1]), flush=True)
        time.sleep(1.0)

    # verificacao final: cada janela ainda recebe execucao ao vivo (so native: CDP)
    final = {"phone_last_event_age_s": round(time.time() - PHONE["last"], 1)}
    if A.mode == "native":
        import asyncio
        import websockets

        async def ev(p, js):
            async with websockets.connect(p["webSocketDebuggerUrl"], max_size=2**26) as ws:
                await ws.send(json.dumps({"id": 1, "method": "Runtime.evaluate",
                                          "params": {"expression": js, "returnByValue": True}}))
                while True:
                    m = json.loads(await ws.recv())
                    if m.get("id") == 1:
                        return (m.get("result", {}).get("result") or {}).get("value")
        js = "(()=>{const m=[...document.body.innerText.matchAll(/\\[sim (\\d+)\\.(\\d)\\]/g)];return m.length?m[m.length-1][0]:null})()"
        final["windows_with_live_text"] = sum(1 for p in cdp_pages() if asyncio.run(ev(p, js)))
        final["windows_open"] = len(cdp_pages())
    hs = http_("GET", "/api/health/loop")[1]
    final["server_alive"] = http_("GET", "/api/ping")[0] == 200
    final["sse_reconnects_total"] = hs.get("sse_connects", 0) - base_conn
    return rows, events, final


def summarize(rows):
    if len(rows) < 6:
        return {}
    n = len(rows)
    first, last = rows[: max(2, n // 6)], rows[-max(2, n // 6):]
    m = lambda xs, k: round(st.mean(x[k] for x in xs if x[k] is not None), 1)
    return {"samples": n, "uss_mb_first_sixth": m(first, "uss_mb"), "uss_mb_last_sixth": m(last, "uss_mb"),
            "uss_server_mb_first_sixth": m(first, "uss_server_mb"), "uss_server_mb_last_sixth": m(last, "uss_server_mb"),
            "uss_mb_max": max(r["uss_mb"] for r in rows), "cpu_pct_mean": m(rows, "cpu_pct"),
            "cpu_pct_max": max(r["cpu_pct"] for r in rows), "cpu_server_pct_mean": m(rows, "cpu_server_pct"), "handles_first": rows[0]["handles"], "handles_last": rows[-1]["handles"],
            "threads_min": min(r["threads"] for r in rows), "threads_max": max(r["threads"] for r in rows),
            "procs_min": min(r["procs"] for r in rows), "procs_max": max(r["procs"] for r in rows),
            "py_procs_max": max(r["py_procs"] for r in rows),
            "ping_p95_ms_worst_interval": max(r["ping_p95_ms"] for r in rows if r["ping_p95_ms"] is not None),
            "ping_max_ms": max(r["ping_max_ms"] for r in rows if r["ping_max_ms"] is not None),
            "loop_max_ms": rows[-1]["loop_max_ms"], "loop_stalls": rows[-1]["stalls"]}


if __name__ == "__main__":
    res = {"mode": A.mode, "windows": A.windows, "minutes": A.minutes, "started": time.strftime("%Y-%m-%d %H:%M:%S")}
    try:
        rows, events, final = main()
        res.update(events=events, final=final, summary=summarize(rows), samples=rows, phone=dict(PHONE))
    finally:
        STOP.set()
        kill_all()
    os.makedirs(A.out, exist_ok=True)
    json.dump(res, open(os.path.join(A.out, f"soak_{A.mode}.json"), "w", encoding="utf-8"), ensure_ascii=False, indent=1)
    print(json.dumps({k: res[k] for k in ("events", "final", "summary", "phone") if k in res}, ensure_ascii=False, indent=1))

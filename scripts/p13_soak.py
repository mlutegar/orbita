"""Órbita P1.3 — teste de estabilidade/carga em ambiente DESCARTÁVEL (nenhuma chamada a modelo, nenhum dado real).

Uso:
    python scripts/p13_soak.py --repo <pasta do Órbita> --minutes 60 --port 18790 --out <pasta de saída>

O que faz:
  * sobe um servidor Órbita com DATA_DIR/projetos temporários (CLAUDE_WEB_DATA_DIR) e token descartável;
  * um simulador DENTRO do processo do servidor (thread) gera streaming intenso (emit), históricos extensos (milhares de itens
    por aba), abas ocupadas, "ferramentas" e subprocessos reais descartáveis (python dormindo) — sem chamar Claude/Codex;
  * o cliente abre/fecha abas, mantém clientes SSE (inclusive um que para de ler e um que reconecta), consulta rotas de
    administração e mede /api/ping; as abas sobem 5 → 10 → 20 ao longo do teste;
  * amostra CPU/memória/threads/handles/conexões/subprocessos do servidor a cada 30 s e compara o início com o fim.
Não grava prompts nem conteúdo de conversa na saída (só números).
"""
import argparse
import http.client
import json
import os
import random
import shutil
import statistics
import subprocess
import sys
import tempfile
import threading
import time

TOKEN = "soak-token-descartavel"
NOWIN = {"creationflags": 0x08000000} if os.name == "nt" else {}


def _pct(a, q):
    a = sorted(a)
    return a[min(len(a) - 1, int(len(a) * q))] if a else 0.0


def _kill_tree(popen):
    """No Windows o python do venv é um lançador: matar só ele deixaria o filho vivo (vazamento do próprio teste)."""
    try:
        import psutil
        p = psutil.Process(popen.pid)
        for c in p.children(recursive=True):
            c.kill()
        p.kill()
    except Exception:  # noqa: BLE001
        popen.kill()


# ───────────────────────────── lado do servidor (simulador) ─────────────────────────────
def server_main(repo):
    sys.path.insert(0, repo)
    os.chdir(repo)
    import asyncio
    import claude_web as cw
    state = {"loop": None}
    orig = cw._exec_monitor_loop

    async def capture():
        state["loop"] = asyncio.get_running_loop()
        await orig()
    cw._exec_monitor_loop = capture

    children = []

    def sim():
        rng = random.Random(7)
        seeded = set()
        while state["loop"] is None:
            time.sleep(0.2)
        lp = state["loop"]
        text = "lorem ipsum dolor sit amet " * 15
        while True:
            keys = list(cw.S.paths)
            for k in keys:
                if k not in seeded:                       # histórico extenso para a aba nova
                    seeded.add(k)                              # grava o JSONL direto (histórico extenso) sem inundar o loop
                    try:
                        with open(cw._history_path(k), "a", encoding="utf-8") as f:
                            for i in range(3000):
                                f.write(json.dumps({"type": "user" if i % 2 == 0 else "assistant", "text": text,
                                                    "seq": i + 1, "id": "s%d" % i, "ts": time.time()}) + "\n")
                    except OSError:
                        pass
                    time.sleep(0.5)
            busy = keys[: max(1, len(keys) // 2)]
            for k in busy:                                 # streaming intenso nas abas "ocupadas"
                lp.call_soon_threadsafe(cw.emit, k, {"type": "assistant", "text": text[: rng.randint(50, 400)]})
                if rng.random() < 0.15:
                    lp.call_soon_threadsafe(cw.emit, k, {"type": "tool", "name": "Bash", "summary": "ls"})
            if rng.random() < 0.01 and len(children) < 8:   # subprocesso real descartável (ferramenta em segundo plano)
                children.append(subprocess.Popen([sys.executable, "-c", "import time; time.sleep(3600)"],
                                                 stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL, **NOWIN))
            if rng.random() < 0.006 and children:
                _kill_tree(children.pop(0))
            time.sleep(0.3)
    threading.Thread(target=sim, daemon=True, name="soak-sim").start()
    sys.argv = ["claude_web.py", "--port", os.environ["CLAUDE_WEB_PORT"]]
    sys.exit(cw._main_guarded())


# ───────────────────────────────────── lado do cliente ──────────────────────────────────
class Client:
    def __init__(self, port):
        self.port = port

    def req(self, method, path, body=None, timeout=120):
        t0 = time.perf_counter()
        st, data = None, b""
        try:
            c = http.client.HTTPConnection("127.0.0.1", self.port, timeout=timeout)
            c.request(method, f"{path}{'&' if '?' in path else '?'}t={TOKEN}", json.dumps(body) if body is not None else None,
                      {"Content-Type": "application/json"})
            r = c.getresponse()
            data, st = r.read(), r.status
            c.close()
        except Exception as e:  # noqa: BLE001
            st = "ERR:" + type(e).__name__
        return time.perf_counter() - t0, st, data


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--repo", required=True)
    ap.add_argument("--minutes", type=float, default=60)
    ap.add_argument("--port", type=int, default=18790)
    ap.add_argument("--out", required=True)
    ap.add_argument("--server", action="store_true", help="(interno) modo servidor")
    a = ap.parse_args()
    if a.server:
        return server_main(a.repo)
    import psutil

    os.makedirs(a.out, exist_ok=True)
    data_dir = tempfile.mkdtemp(prefix="soak13d_")
    proj_dir = tempfile.mkdtemp(prefix="soak13p_")
    json.dump({"scan_roots": [proj_dir], "project_folders": [proj_dir], "lazy_start": True},
              open(os.path.join(data_dir, "claude_web_config.json"), "w"))
    env = dict(os.environ, CLAUDE_WEB_DATA_DIR=data_dir, CLAUDE_WEB_TOKEN=TOKEN, CLAUDE_WEB_PORT=str(a.port),
               PYTHONIOENCODING="utf-8")
    srv = subprocess.Popen([sys.executable, os.path.abspath(__file__), "--server", "--repo", a.repo, "--out", a.out,
                            "--port", str(a.port)], env=env,
                           stdout=open(os.path.join(data_dir, "server.log"), "w"), stderr=subprocess.STDOUT, **NOWIN)
    cl = Client(a.port)
    for _ in range(120):
        if cl.req("GET", "/api/ping", timeout=2)[1] == 200:
            break
        time.sleep(0.5)
    else:
        print("servidor não subiu")
        return 2
    proc = psutil.Process(srv.pid)
    for c in psutil.net_connections(kind="inet"):          # no Windows o python do venv é só um lançador: mede o dono da porta
        if c.laddr and c.laddr.port == a.port and c.status == "LISTEN" and c.pid:
            proc = psutil.Process(c.pid)
            break
    t_start, t_end = time.time(), time.time() + a.minutes * 60
    stop = threading.Event()
    lock = threading.Lock()
    lat = {"ping": [], "open": [], "close": [], "health": [], "ports": [], "sse_hello": [], "ru": []}
    errs = {"count": 0, "total": 0}
    tabs = []                                              # chaves abertas pelo teste
    samples = []

    def rec(name, dt, st):
        with lock:
            lat[name].append((time.time() - t_start, dt))
            errs["total"] += 1
            if not (isinstance(st, int) and st < 500 and st != 0):
                errs["count"] += 1

    def target_tabs():                                      # 5 → 10 → 20 em terços do tempo
        f = (time.time() - t_start) / max(1.0, (t_end - t_start))
        return 5 if f < 1 / 3 else (10 if f < 2 / 3 else 20)

    def tab_manager():
        n = 0
        while not stop.is_set():
            want = target_tabs()
            if len(tabs) < want:
                n += 1
                pd = os.path.join(proj_dir, "p%d" % n)
                os.makedirs(pd, exist_ok=True)
                dt, st, data = cl.req("POST", "/api/open", {"path": pd, "request_id": "soak%d" % n})
                rec("open", dt, st)
                try:
                    tabs.append(json.loads(data)["key"])
                except Exception:  # noqa: BLE001
                    pass
            time.sleep(2)

    def churn():                                            # abre e fecha aba repetidamente
        n = 0
        while not stop.is_set():
            n += 1
            pd = os.path.join(proj_dir, "c%d" % n)
            os.makedirs(pd, exist_ok=True)
            dt, st, data = cl.req("POST", "/api/open", {"path": pd, "request_id": "churn%d" % n})
            rec("open", dt, st)
            try:
                k = json.loads(data)["key"]
                stop.wait(3)                                    # a aba existe um instante, como no uso real
                dt, st, _ = cl.req("POST", "/api/close", {"key": k})
                rec("close", dt, st)
            except Exception:  # noqa: BLE001
                pass
            stop.wait(10)

    def pinger():
        while not stop.is_set():
            dt, st, _ = cl.req("GET", "/api/ping", timeout=60)
            rec("ping", dt, st)
            stop.wait(0.5)

    def admin():                                            # o que a interface consulta de tempos em tempos
        while not stop.is_set():
            if tabs:
                k = random.choice(tabs)
                dt, st, _ = cl.req("GET", "/api/exec/health?key=" + k)
                rec("health", dt, st)
                dt, st, _ = cl.req("GET", "/api/ports/detect?key=" + k)
                rec("ports", dt, st)
            dt, st, _ = cl.req("GET", "/api/ru/status")
            rec("ru", dt, st)
            stop.wait(3)

    def sse_client(mode):
        while not stop.is_set():
            t0 = time.perf_counter()
            try:
                c = http.client.HTTPConnection("127.0.0.1", a.port, timeout=90)
                c.request("GET", "/api/events?t=" + TOKEN)
                r = c.getresponse()
                got = b""
                while b'"type": "hello"' not in got and b'"type":"hello"' not in got:
                    ch = r.read1(65536)
                    if not ch:
                        break
                    got += ch
                rec("sse_hello", time.perf_counter() - t0, 200)
                until = time.time() + (60 if mode == "reconnect" else 3600)
                while not stop.is_set() and time.time() < until:
                    if mode == "lossy":                     # para de ler: o servidor tem de soltar este assinante
                        stop.wait(5)
                        continue
                    r.read1(65536)
                c.close()
            except Exception:  # noqa: BLE001
                stop.wait(2)
            if mode == "lossy":
                stop.wait(120)

    def sampler():
        prev = None
        while not stop.is_set():
            try:
                kids = proc.children(recursive=True)
                io = proc.io_counters()
                s = {"t": round(time.time() - t_start), "rss_mb": round(proc.memory_info().rss / 1e6, 1),
                     "threads": proc.num_threads(), "handles": proc.num_handles() if hasattr(proc, "num_handles") else proc.num_fds(),
                     "cpu": proc.cpu_percent(interval=None), "children": len(kids),
                     "conns": len(proc.net_connections()) if hasattr(proc, "net_connections") else len(proc.connections()),
                     "tabs": len(tabs), "write_mb": round(io.write_bytes / 1e6, 1)}
                try:
                    lh = json.loads(cl.req("GET", "/api/health/loop", timeout=10)[2]).get("loop") or {}
                    s["loop_p95_ms"], s["loop_max_ms"], s["stalls"] = lh.get("p95_ms"), lh.get("max_recent_ms"), lh.get("stalls")
                except Exception:  # noqa: BLE001
                    s["loop_p95_ms"] = None
                samples.append(s)
                with open(os.path.join(a.out, "samples.jsonl"), "a") as f:
                    f.write(json.dumps(s) + "\n")
            except Exception as e:  # noqa: BLE001
                samples.append({"err": str(e)})
            stop.wait(30)

    proc.cpu_percent(interval=None)
    ths = [threading.Thread(target=f, daemon=True) for f in (tab_manager, churn, pinger, admin, sampler)]
    ths += [threading.Thread(target=sse_client, args=(m,), daemon=True) for m in ("steady", "reconnect", "lossy", "steady")]
    [t.start() for t in ths]
    print("soak iniciado; fim previsto em %.0f min" % a.minutes, flush=True)
    while time.time() < t_end and srv.poll() is None:
        time.sleep(5)
    stop.set()
    time.sleep(2)
    alive = srv.poll() is None

    def window(name, lo, hi):
        v = [d for t, d in lat[name] if lo <= t < hi]
        return v

    dur = time.time() - t_start
    third = dur / 3
    res = {"minutes": round(dur / 60, 1), "server_alive_at_end": alive, "requests": errs["total"], "failures": errs["count"],
           "failure_rate": round(errs["count"] / max(1, errs["total"]), 5)}
    for name in lat:
        allv = [d for _t, d in lat[name]]
        res[name] = {"n": len(allv), "p50_ms": round(statistics.median(allv) * 1000, 1) if allv else 0,
                     "p95_ms": round(_pct(allv, .95) * 1000, 1), "max_ms": round(max(allv) * 1000, 1) if allv else 0,
                     "p95_ms_per_third": [round(_pct(window(name, i * third, (i + 1) * third), .95) * 1000, 1) for i in range(3)]}
    ok = [s for s in samples if "rss_mb" in s]
    if len(ok) >= 4:
        q = max(1, len(ok) // 4)
        first, last = ok[1:q + 1] or ok[:q], ok[-q:]
        for fld in ("rss_mb", "threads", "handles", "conns", "children", "cpu"):
            res["resource_" + fld] = {"start_avg": round(statistics.mean(s[fld] for s in first), 1),
                                      "end_avg": round(statistics.mean(s[fld] for s in last), 1),
                                      "max": max(s[fld] for s in ok)}
    try:
        h = cl.req("GET", "/api/health/loop")[2]
        res["loop_health"] = json.loads(h).get("loop") if alive else None
    except Exception:  # noqa: BLE001
        pass
    json.dump(res, open(os.path.join(a.out, "summary.json"), "w"), indent=2)
    print(json.dumps(res, indent=2))
    kids = []
    try:
        kids = proc.children(recursive=True)
    except Exception:  # noqa: BLE001
        pass
    try:
        srv.terminate()
        srv.wait(15)
    except Exception:  # noqa: BLE001
        srv.kill()
    for k in kids:                                                # subprocessos descartáveis do simulador
        try:
            k.kill()
        except Exception:  # noqa: BLE001
            pass
    try:
        shutil.copytree(os.path.join(data_dir, "diag"), os.path.join(a.out, "diag"))
        shutil.copy(os.path.join(data_dir, "server.log"), os.path.join(a.out, "server.log"))
    except Exception:  # noqa: BLE001
        pass
    shutil.rmtree(data_dir, ignore_errors=True)
    shutil.rmtree(proj_dir, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())

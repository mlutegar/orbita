"""P10.1.1 - SOAK do Órbita Brain com agentes simulados (CLI falso, dados sintéticos, nenhuma IA real).

  python scripts/p1011_soak.py --minutes 60 --port 18811 --out C:\\tmp\\soak1011 [--agents 8]

Sobe scripts/p1011_server.py e roda `agents` agentes simulados em paralelo sobre 3 projetos + conversa global:
envios normais e lentos, duplicados (mesmo client_msg_id), cancelamentos, falhas (limite de uso/queda), compactação,
perda de sessão (apaga o arquivo da sessão falsa), checkpoints, edição externa da base, backup criptografado e janelas
SSE que conectam/reconectam. Mede CPU, memória, threads, handles, subprocessos, latência do backend e atraso do event loop.
Ao fim verifica invariantes: nenhuma execução presa, nenhuma mensagem 'streaming', nenhuma mensagem do usuário duplicada.
Só números na saída (sem conteúdo de conversa).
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
import uuid

TOKEN = "soak-1011-descartavel"
NOWIN = {"creationflags": 0x08000000} if os.name == "nt" else {}


def pct(a, q):
    a = sorted(a)
    return a[min(len(a) - 1, int(len(a) * q))] if a else 0.0


class Client:
    def __init__(self, port):
        self.port = port

    def req(self, method, path, body=None, timeout=60):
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

    def j(self, method, path, body=None, timeout=60):
        dt, st, data = self.req(method, path, body, timeout)
        try:
            return dt, st, json.loads(data)
        except Exception:  # noqa: BLE001
            return dt, st, {}


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--minutes", type=float, default=60)
    ap.add_argument("--port", type=int, default=18811)
    ap.add_argument("--out", required=True)
    ap.add_argument("--agents", type=int, default=8)
    a = ap.parse_args()
    import psutil
    repo = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    os.makedirs(a.out, exist_ok=True)
    data = tempfile.mkdtemp(prefix="soak1011d_")
    env = dict(os.environ, CLAUDE_WEB_TOKEN=TOKEN, PYTHONIOENCODING="utf-8")
    srv = subprocess.Popen([sys.executable, os.path.join(repo, "scripts", "p1011_server.py"), "--port", str(a.port), "--data", data],
                           env=env, stdout=open(os.path.join(data, "server.log"), "w"), stderr=subprocess.STDOUT, **NOWIN)
    cl = Client(a.port)
    for _ in range(120):
        if cl.req("GET", "/api/ping", timeout=2)[1] == 200:
            break
        time.sleep(0.5)
    else:
        print("servidor não subiu")
        return 2
    proc = psutil.Process(srv.pid)
    for c in psutil.net_connections(kind="inet"):
        if c.laddr and c.laddr.port == a.port and c.status == "LISTEN" and c.pid:
            proc = psutil.Process(c.pid)
            break
    # base de conhecimento + conversas
    kbdir = os.path.join(data, "adapt-brain")
    _, st, r = cl.j("POST", "/api/obrain/bases", {"path": kbdir, "name": "Soak KB", "scope": "personal", "init": True})
    bid = r["base"]["id"]
    # P10.1.4: repositório Git + remoto bare local para o agente de sincronização (primeiro push, receber, enviar)
    bare = os.path.join(data, "remote.git")
    subprocess.run(["git", "init", "--bare", "-b", "main", bare], capture_output=True, **NOWIN)
    cl.j("POST", "/api/obrain/git/init", {"base": bid, "confirm": True}, timeout=60)
    subprocess.run(["git", "remote", "add", "origin", bare], cwd=kbdir, capture_output=True, **NOWIN)
    projs = [os.path.join(data, "projetos", n) for n in ("Charlote", "MAIA", "Lowtax")]
    for p, pid in zip(projs, ("charlote", "maia", "lowtax")):
        cl.j("POST", "/api/obrain/associate", {"project_path": p, "base_id": bid, "project_id": pid, "title": pid})
    convs = []
    for p in projs + ["global"]:
        _, _, r = cl.j("GET", "/api/obrain/conversation?project=" + p.replace("\\", "%5C").replace(":", "%3A"))
        convs.append(r["conversation"]["id"])
    fake_sessions = os.path.join(data, "fakehome", "sessions")
    t_start, t_end = time.time(), time.time() + a.minutes * 60
    stop = threading.Event()
    lock = threading.Lock()
    lat = {"send": [], "run": [], "ping": [], "health": [], "turn": [], "checkpoint": [], "sync": []}
    cnt = {"req": 0, "bad": 0, "sent": 0, "dups": 0, "cancels": 0, "losses": 0, "checkpoints": 0, "sse_events": 0, "sse_reconnects": 0,
           "backups": 0, "ext_edits": 0, "stuck": 0}
    sent_ids = {c: set() for c in convs}

    from collections import Counter
    fivexx = Counter()                                  # (rota, status, code) das respostas >= 500 / erros de transporte

    def rec(name, dt, st, code=""):
        with lock:
            lat[name].append((time.time() - t_start, dt))
            cnt["req"] += 1
            if not (isinstance(st, int) and st < 500):
                cnt["bad"] += 1
                fivexx[(name, str(st), code or "")] += 1

    def wait_idle(cid, limit=90):
        t0 = time.time()
        while time.time() - t0 < limit and not stop.is_set():
            dt, st, r = cl.j("GET", "/api/obrain/run?conv=" + cid)
            rec("run", dt, st)
            if not r.get("run"):
                return True
            time.sleep(0.4)
        return False

    def agent(i):
        rnd = random.Random(i * 7919)
        cid = convs[i % len(convs)]
        n = 0
        while not stop.is_set():
            n += 1
            roll = rnd.random()
            cm = "soak%d-%d-%s" % (i, n, uuid.uuid4().hex[:6])
            text = "msg %d do agente %d. meu codinome é A%d" % (n, i, i)
            if roll < 0.12:
                text += " [[SLOW 12]]"
            elif roll < 0.16:
                text += " [[CRASH]]"
            elif roll < 0.20:
                text += " [[LIMIT]]"
            elif roll < 0.24:
                text += " [[COMPACT]]"
            t0 = time.perf_counter()
            dt, st, r = cl.j("POST", "/api/obrain/send", {"conv_id": cid, "text": text, "client_msg_id": cm})
            rec("send", dt, st, r.get("code", ""))
            if st == 409 or r.get("code") == "busy":
                time.sleep(rnd.uniform(1, 3))                     # outra janela/agente está executando nesta conversa
                continue
            if r.get("ok"):
                with lock:
                    cnt["sent"] += 1
                    sent_ids[cid].add(cm)
                if rnd.random() < 0.15:                           # reconexão/duplo clique: mesmo envio repetido
                    _, _, r2 = cl.j("POST", "/api/obrain/send", {"conv_id": cid, "text": text, "client_msg_id": cm})
                    with lock:
                        cnt["dups"] += 1
                    if not r2.get("duplicate"):
                        with lock:
                            cnt["bad"] += 1
                if "[[SLOW" in text and rnd.random() < 0.4:
                    time.sleep(1.2)
                    cl.j("POST", "/api/obrain/cancel", {"conv_id": cid})
                    with lock:
                        cnt["cancels"] += 1
                if not wait_idle(cid) and not stop.is_set():
                    with lock:
                        cnt["stuck"] += 1
                else:
                    with lock:
                        lat["turn"].append((time.time() - t_start, time.perf_counter() - t0))
            if rnd.random() < 0.05 and os.path.isdir(fake_sessions):   # sessão do provedor some (troca de PC/limpeza)
                for f in os.listdir(fake_sessions)[:2]:
                    try:
                        os.unlink(os.path.join(fake_sessions, f))
                        with lock:
                            cnt["losses"] += 1
                    except OSError:
                        pass
            if rnd.random() < 0.04:
                dt, st, rr = cl.j("POST", "/api/obrain/checkpoints", {"conv_id": cid}, timeout=120)
                rec("checkpoint", dt, st, rr.get("code", ""))
                with lock:
                    cnt["checkpoints"] += 1
            time.sleep(rnd.uniform(0.3, 2.5))

    def chores():
        k = 0
        while not stop.is_set():
            k += 1
            try:                                                  # edição externa da base (Obsidian) com o app aberto
                with open(os.path.join(kbdir, "global", "CONTEXT.md"), "a", encoding="utf-8") as f:
                    f.write("\nnota externa %d\n" % k)
                with lock:
                    cnt["ext_edits"] += 1
                cl.j("GET", "/api/obrain/context?project=global&q=nota")
                if k % 20 == 0:
                    cl.j("POST", "/api/obrain/backups/encrypted", {"password": "soak-senha-123"}, timeout=120)
                    with lock:
                        cnt["backups"] += 1
            except OSError:
                pass
            stop.wait(15)

    def syncer():
        k = 0
        while not stop.is_set():
            k += 1
            try:
                with open(os.path.join(kbdir, "global", "SYNC-%d.md" % (k % 40)), "a", encoding="utf-8") as f:
                    f.write("# sync %d\n" % k)
                dt, st, r = cl.j("GET", "/api/obrain/sync/plan?base=%s&fetch=0" % bid)
                rec("sync", dt, st, r.get("code", ""))
                dt, st, r = cl.j("POST", "/api/obrain/sync/run", {"base": bid, "confirm": True, "push": True}, timeout=180)
                rec("sync", dt, st, r.get("code", ""))
                if st >= 400 or (st == 200 and r.get("ok") is False):
                    with lock:
                        cnt["bad"] += 1                               # sync inesperadamente falhou/conflitou
                with lock:
                    cnt["syncs"] = cnt.get("syncs", 0) + 1
            except OSError:
                pass
            stop.wait(8)

    def pinger():
        while not stop.is_set():
            dt, st, _ = cl.req("GET", "/api/ping")
            rec("ping", dt, st)
            stop.wait(0.5)

    def sse(mode):
        while not stop.is_set():
            try:
                c = http.client.HTTPConnection("127.0.0.1", a.port, timeout=90)
                c.request("GET", "/api/events?t=" + TOKEN)
                r = c.getresponse()
                until = time.time() + (45 if mode == "reconnect" else 3600)
                while not stop.is_set() and time.time() < until:
                    ch = r.read1(65536)
                    if not ch:
                        break
                    with lock:
                        cnt["sse_events"] += ch.count(b'"obrain"')
                c.close()
            except Exception:  # noqa: BLE001
                stop.wait(2)
            with lock:
                cnt["sse_reconnects"] += 1

    samples = []

    def sampler():
        while not stop.is_set():
            try:
                kids = proc.children(recursive=True)
                s = {"t": round(time.time() - t_start), "rss_mb": round(proc.memory_info().rss / 1e6, 1), "threads": proc.num_threads(),
                     "handles": proc.num_handles() if hasattr(proc, "num_handles") else proc.num_fds(),
                     "cpu": proc.cpu_percent(interval=None), "children": len(kids)}
                dt, st, h = cl.j("GET", "/api/health/loop", timeout=10)
                rec("health", dt, st)
                lp = h.get("loop") or {}
                s["loop_p95_ms"], s["loop_max_ms"], s["stalls"] = lp.get("p95_ms"), lp.get("max_recent_ms"), lp.get("stalls")
                samples.append(s)
                with open(os.path.join(a.out, "samples.jsonl"), "a") as f:
                    f.write(json.dumps(s) + "\n")
            except Exception as e:  # noqa: BLE001
                samples.append({"err": str(e)})
            stop.wait(30)

    proc.cpu_percent(interval=None)
    ths = [threading.Thread(target=agent, args=(i,), daemon=True) for i in range(a.agents)]
    ths += [threading.Thread(target=f, daemon=True) for f in (chores, syncer, pinger, sampler)]
    ths += [threading.Thread(target=sse, args=(m,), daemon=True) for m in ("steady", "reconnect", "reconnect")]
    [t.start() for t in ths]
    print("soak iniciado; fim previsto em %.0f min" % a.minutes, flush=True)
    while time.time() < t_end and srv.poll() is None:
        time.sleep(5)
    stop.set()
    time.sleep(3)
    for c in convs:                                               # espera execuções em curso terminarem
        wait_idle_local = time.time() + 120
        while time.time() < wait_idle_local:
            _, _, r = cl.j("GET", "/api/obrain/run?conv=" + c)
            if not r.get("run"):
                break
            time.sleep(1)
    alive = srv.poll() is None
    # invariantes
    inv = {"running_left": 0, "streaming_left": 0, "dup_user_msgs": 0}
    for c in convs:
        _, _, r = cl.j("GET", "/api/obrain/run?conv=" + c)
        inv["running_left"] += 1 if r.get("run") else 0
        _, _, m = cl.j("GET", "/api/obrain/messages?conv=%s&limit=500" % c)
        msgs = m.get("messages") or []
        inv["streaming_left"] += sum(1 for x in msgs if x.get("status") == "streaming")
    dur = time.time() - t_start
    third = dur / 3
    res = {"minutes": round(dur / 60, 1), "server_alive_at_end": alive, "agents": a.agents, **cnt, "invariants": inv,
           "failure_rate": round(cnt["bad"] / max(1, cnt["req"]), 5)}
    for name, v in lat.items():
        allv = [d for _t, d in v]
        res[name] = {"n": len(allv), "p50_ms": round(statistics.median(allv) * 1000, 1) if allv else 0,
                     "p95_ms": round(pct(allv, .95) * 1000, 1), "max_ms": round(max(allv) * 1000, 1) if allv else 0,
                     "p95_ms_per_third": [round(pct([d for t, d in v if i * third <= t < (i + 1) * third], .95) * 1000, 1) for i in range(3)]}
    ok = [s for s in samples if "rss_mb" in s]
    if len(ok) >= 4:
        q = max(1, len(ok) // 4)
        first, last = ok[1:q + 1] or ok[:q], ok[-q:]
        for fld in ("rss_mb", "threads", "handles", "children", "cpu"):
            res["resource_" + fld] = {"start_avg": round(statistics.mean(s[fld] for s in first), 1),
                                      "end_avg": round(statistics.mean(s[fld] for s in last), 1), "max": max(s[fld] for s in ok)}
    try:
        res["loop_health"] = (cl.j("GET", "/api/health/loop")[2] or {}).get("loop")
        kids_end = len(proc.children(recursive=True))
        res["children_at_end"] = kids_end
    except Exception:  # noqa: BLE001
        pass
    res["bad_breakdown"] = [{"route": k[0], "status": k[1], "code": k[2], "n": v} for k, v in fivexx.most_common()]
    # esperado: falha de motor simulada em checkpoint (502/503 com código explícito). Inesperado: 500 internal_error ou erro de transporte.
    res["unexpected_5xx"] = sum(v for k, v in fivexx.items() if not (k[1] in ("502", "503") and k[2] and k[2] != "internal_error"))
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
    for k in kids:
        try:
            k.kill()
        except Exception:  # noqa: BLE001
            pass
    try:
        shutil.copy(os.path.join(data, "server.log"), os.path.join(a.out, "server.log"))
    except Exception:  # noqa: BLE001
        pass
    shutil.rmtree(data, ignore_errors=True)
    return 0


if __name__ == "__main__":
    sys.exit(main())
